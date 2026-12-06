"""Test final forward tracking reserve while matching both earlier cusps."""
import gzip
import hashlib
import itertools
import json
import math
import os
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import CAP, EXP, NATIVE, OUT, PREVIOUS, RESPONSE_LENGTHS, ROOT, SCOPE, SPEEDS, STOP, load


def run(worker, modules, final_speed, final_response):
    _, dense, fixed, _ = modules
    committed = worker.committed
    read = worker.read
    task = read(NATIVE / "staggered_partition/TASK.json")
    folder = SCOPE / "vehicle"
    setup = read(folder / "SETUP.json")
    assert setup["actor"] is None and not setup["dynamic"]
    public = worker.public_setup(setup)

    import mujoco as mj
    import policy

    model = mj.MjModel.from_binary_path(str(folder / "scene_model.mjb"))
    data = mj.MjData(model)
    with np.load(folder / "INITIAL_STATE.npz", allow_pickle=False) as archive:
        mj.mj_setState(model, data, archive["state"], mj.mjtState.mjSTATE_INTEGRATION)
    assert data.time == 0.
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        packet, = json.load(stream)
    assert packet["time"] == 0. and packet["native_tick"] == 0
    w, xq, yq, zq = data.qpos[3:7]
    yaw = math.atan2(2 * (w * zq + xq * yq), 1 - 2 * (yq * yq + zq * zq))
    body = (*data.qpos[:2], yaw, float(data.qvel[0] * math.cos(yaw) + data.qvel[1] * math.sin(yaw)), float(data.qvel[5]))
    adapter = worker.exact.exact_adapter(dense.ref, public)
    assert np.array_equal(adapter.last, data.ctrl[setup["actuator_ids"]])
    start = SimpleNamespace(count=0, body=lambda: body, d=data, adapter=adapter)
    root = fixed.live_origin(start, 0.)
    initial = fixed.rpccr_pose.initial(root)
    initial["state"][4] = root["lateral_m_s"]
    predictor = committed.control.predictor(fixed, worker.exact, public, initial)
    field = policy.Gate(public).footprint
    path = np.asarray(task["signed_path"])
    points = path[1:, 3]
    cuts = [0, *(np.flatnonzero(np.diff(points)) + 1).tolist(), len(path) - 1]
    assert tuple(int(points[index]) for index in cuts[:-1]) == (1, -1, 1)

    requests, spans = [], []
    moving = 0
    for phase, (begin, end) in enumerate(zip(cuts[:-1], cuts[1:], strict=True)):
        gear = int(points[begin])
        speed = final_speed if phase == 2 else (.06 if gear > 0 else -.04)
        response = final_response if phase == 2 else .18
        segment = path[begin:end + 1, :3]
        diffs = np.diff(segment[:, :2], axis=0)
        lengths = np.linalg.norm(diffs, axis=1)
        assert np.all(lengths > 0.)
        arc = np.r_[0., np.cumsum(lengths)]
        angles = np.unwrap(segment[:, 2])
        last_control = predictor.adapter.last.copy()
        assert np.max(abs(last_control[2:])) <= 1e-10
        assert np.linalg.norm(predictor.state[3:5]) <= .003 and abs(predictor.state[5]) <= .003
        states, controls = [predictor.state.copy()], []
        cursor = 0
        request = (0., 0.)
        reached = False
        local_steps = 0
        while moving < CAP:
            if local_steps % 5 == 0:
                x, y, yaw = predictor.state[:3]
                rear = np.array([x - .30 * math.cos(yaw), y - .30 * math.sin(yaw)])
                goal_distance = math.dist((x, y), task["goal_xy"])
                heading_error = abs(math.remainder(yaw - task["goal_yaw"], math.tau))
                if phase == 2:
                    reached = goal_distance <= .34 and heading_error <= .15
                else:
                    reached = math.dist(rear, segment[-1, :2]) <= .03 and abs(math.remainder(yaw - angles[-1], math.tau)) <= .10
                if reached:
                    break
                first = max(0, cursor - 2)
                last = min(len(lengths), cursor + 15)
                displacement = rear - segment[first:last, :2]
                vectors = diffs[first:last]
                clipped = np.clip(np.einsum("ij,ij->i", displacement, vectors) / lengths[first:last] ** 2, 0., 1.)
                residual = displacement - clipped[:, None] * vectors
                best = int(np.argmin(np.einsum("ij,ij->i", residual, residual)))
                index = first + best
                cursor = max(cursor, index)
                along = arc[index] + clipped[best] * lengths[index]
                tangent = float(np.interp(along, arc, angles))
                lateral = float(residual[best] @ np.array([-math.sin(tangent), math.cos(tangent)]))
                left, right = max(0., along - .06), min(arc[-1], along + .10)
                feedforward = gear * (np.interp(right, arc, angles) - np.interp(left, arc, angles)) / (right - left)
                correction = 1.4 * gear * math.remainder(tangent - yaw, math.tau) / response - .55 * lateral / response ** 2
                curvature = float(np.clip(feedforward + correction, -1 / 1.32, 1 / 1.32))
                request = (speed, speed * curvature)
            state, control = predictor.step(*request)
            states.append(state)
            controls.append(control)
            requests.append(request)
            moving += 1
            local_steps += 1

        for _ in range(STOP):
            state, control = predictor.step(0., 0.)
            states.append(state)
            controls.append(control)
            requests.append((0., 0.))
        states, controls = np.asarray(states), np.asarray(controls)
        legal = committed.control.legal_state(states, controls, last_control, public)
        direction = bool(np.min(gear * controls[:, 2:]) >= -1e-10)
        stopped = bool(np.max(abs(controls[-1, 2:])) <= 1e-10 and
                       np.linalg.norm(states[-1, 3:5]) <= .003 and abs(states[-1, 5]) <= .003)
        clearances = policy.pose_values(field, states[:, :3]) - committed.shared.GEOMETRY_PADDING
        worst = int(np.argmin(clearances))
        static = float(clearances[worst])
        passed = bool(reached and legal and direction and stopped and static >= committed.FLOOR)
        spans.append({
            "gear": gear, "motion_native": local_steps, "stop_native": STOP,
            "reached": reached, "legal": legal, "gear_sign_valid": direction, "stopped": stopped,
            "static_lower_m": static, "worst_static_native_offset": worst,
            "worst_static_pose": states[worst, :3].tolist(), "passed": passed, "terminal_body": states[-1, :3].tolist(),
        })
        if not passed:
            break

    terminal = predictor.state
    terminal_distance = math.dist(terminal[:2], task["goal_xy"])
    heading = abs(math.remainder(float(terminal[2]) - task["goal_yaw"], math.tau))
    passed = len(spans) == 3 and all(span["passed"] for span in spans) and terminal_distance <= .45 and heading <= .15
    return {"completed": True, "modeled_signed_plan_admitted": passed, "segments": spans, "moving_native": moving,
            "terminal_distance_m": terminal_distance, "terminal_heading_rad": heading,
            "new_physical_steps": 0, "new_formal_assignments": 0, "physical_authority": False}, requests


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        worker = common.bind_worker()
        output = OUT / "drive/RESULT.json"
        output.parent.mkdir()
        modules = worker.committed.reference.modules()
        previous = base.read(PREVIOUS / "drive/RESULT.json")
        candidates = []
        schedules = []
        for speed, length in itertools.product(SPEEDS, RESPONSE_LENGTHS):
            result, requests = run(worker, modules, speed, length)
            compare = result["segments"] if (speed, length) == (.06, .18) else result["segments"][:2]
            for actual, archived in zip(compare, previous["segments"], strict=len(compare) == 3):
                assert all(actual[name] == value for name, value in archived.items()), (speed, length, archived)
            result.update(final_speed_m_s=speed, final_response_length_m=length)
            candidates.append(result)
            schedules.append(requests)
        eligible = [index for index, candidate in enumerate(candidates) if candidate["modeled_signed_plan_admitted"]]
        selected = min(eligible, key=lambda index: candidates[index]["moving_native"], default=None)
        if selected is not None:
            (OUT / "drive/SIGNED_REQUESTS.json").write_text(
                json.dumps(schedules[selected], separators=(",", ":")) + "\n")
        base.record.save(output, base.record.transport.encoded({
            "completed": True, "candidates": candidates, "selected": candidates[selected] if selected is not None else None,
            "new_physical_steps": 0, "new_formal_assignments": 0, "physical_authority": False}))


if __name__ == "__main__":
    main()
