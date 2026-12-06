"""Qualify a full signed reference with the exact common allocator and brakes."""
import gzip
import json
import math
from types import SimpleNamespace

import numpy as np


STOP = 2200
CAP = 24000
RESPONSE = .18


def make_root(folder, worker, dense, fixed, public):
    import mujoco as mj

    model = mj.MjModel.from_binary_path(str(folder / "scene_model.mjb"))
    data = mj.MjData(model)
    with np.load(folder / "INITIAL_STATE.npz", allow_pickle=False) as archive:
        mj.mj_setState(model, data, archive["state"], mj.mjtState.mjSTATE_INTEGRATION)
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        packet, = json.load(stream)
    assert packet["native_tick"] == packet["time"] == data.time == 0.
    w, x, y, z = data.qpos[3:7]
    yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    assert np.array_equal(data.qpos[:2], packet["xy"]) and float(np.float32(yaw)) == packet["yaw"]
    velocity = data.qvel[0] * math.cos(yaw) + data.qvel[1] * math.sin(yaw)
    body = (*data.qpos[:2], yaw, float(velocity), float(data.qvel[5]))
    adapter = worker.exact.exact_adapter(dense.ref, public)
    assert np.array_equal(adapter.last, data.ctrl[public["actuator_ids"]])
    start = SimpleNamespace(count=0, body=lambda: body, d=data, adapter=adapter)
    root = fixed.live_origin(start, 0.)
    initial = fixed.rpccr_pose.initial(root)
    initial["state"][4] = root["lateral_m_s"]
    return initial


def track(predictor, segment, gear, task, final, allowance):
    speed = .06 if gear > 0 else -.04
    diffs = np.diff(segment[:, :2], axis=0)
    lengths = np.linalg.norm(diffs, axis=1)
    assert np.all(lengths > 0.)
    arc = np.r_[0., np.cumsum(lengths)]
    angles = np.unwrap(segment[:, 2])
    cursor = 0
    states, controls, requests = [predictor.state.copy()], [], []
    reached = False
    for step in range(allowance):
        if step % 5 == 0:
            x, y, yaw = predictor.state[:3]
            rear = np.array([x - .30 * math.cos(yaw), y - .30 * math.sin(yaw)])
            if final:
                reached = (math.dist((x, y), task["goal_xy"]) <= .34
                           and abs(math.remainder(yaw - task["goal_yaw"], math.tau)) <= .15)
            else:
                reached = (math.dist(rear, segment[-1, :2]) <= .03
                           and abs(math.remainder(yaw - angles[-1], math.tau)) <= .10)
            if reached:
                break
            first, last = max(0, cursor - 2), min(len(lengths), cursor + 15)
            displacement, vectors = rear - segment[first:last, :2], diffs[first:last]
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
            correction = 1.4 * gear * math.remainder(tangent - yaw, math.tau) / RESPONSE - .55 * lateral / RESPONSE ** 2
            curvature = float(np.clip(feedforward + correction, -1 / 1.32, 1 / 1.32))
            request = (speed, speed * curvature)
        state, control = predictor.step(*request)
        states.append(state)
        controls.append(control)
        requests.append(request)
    normal = len(requests)
    for _ in range(STOP):
        state, control = predictor.step(0., 0.)
        states.append(state)
        controls.append(control)
        requests.append((0., 0.))
    return reached, normal, np.asarray(states), np.asarray(controls), requests


def qualify(worker, modules, folder, task):
    import policy

    _, dense, fixed, _ = modules
    committed = worker.committed
    setup = worker.read(folder / "SETUP.json")
    assert setup["actor"] is None and not setup["dynamic"]
    public = worker.public_setup(setup)
    initial = make_root(folder, worker, dense, fixed, public)
    predictor = committed.control.predictor(fixed, worker.exact, public, initial)
    field = policy.Gate(public).footprint
    path = np.asarray(task["signed_path"])
    gears = path[1:, 3]
    cuts = [0, *(np.flatnonzero(np.diff(gears)) + 1).tolist(), len(gears)]
    assert set(gears) <= {-1., 1.}
    segments, schedule = [], []
    normal_budget = CAP - STOP * (len(cuts) - 1)
    assert normal_budget > 0
    moving = 0
    for index, (begin, end) in enumerate(zip(cuts[:-1], cuts[1:], strict=True)):
        gear = int(gears[begin])
        previous = predictor.adapter.last.copy()
        assert np.max(abs(previous[2:])) <= 1e-10 and np.linalg.norm(predictor.state[3:5]) <= .003
        assert abs(predictor.state[5]) <= .003
        reached, normal, states, controls, requests = track(predictor, path[begin:end + 1, :3], gear,
                                                           task, index == len(cuts) - 2, normal_budget - moving)
        clearances = policy.pose_values(field, states[:, :3]) - committed.shared.GEOMETRY_PADDING
        minimum = float(clearances.min())
        stopped = bool(np.max(abs(controls[-1, 2:])) <= 1e-10 and np.linalg.norm(states[-1, 3:5]) <= .003
                       and abs(states[-1, 5]) <= .003)
        legal = committed.control.legal_state(states, controls, previous, public)
        signed = bool(np.min(gear * controls[:, 2:]) >= -1e-10)
        passed = bool(normal > 0 and reached and stopped and legal and signed and minimum >= committed.FLOOR)
        segments.append({"gear": gear, "motion_native": normal, "stop_native": STOP, "static_lower_m": minimum,
                         "reached": reached, "stopped": stopped, "legal": legal, "gear_sign_valid": signed, "passed": passed})
        moving += normal
        if not passed:
            break
        schedule.extend(requests)
    terminal = predictor.state
    distance = math.dist(terminal[:2], task["goal_xy"])
    heading = abs(math.remainder(terminal[2] - task["goal_yaw"], math.tau))
    passed = (len(segments) == len(cuts) - 1 and all(row["passed"] for row in segments)
              and distance <= .45 and heading <= .15)
    profile = {"modeled_signed_plan_admitted": bool(passed), "moving_native": moving, "segments": segments,
               "terminal_distance_m": distance, "terminal_heading_rad": heading, "total_native_cap": CAP}
    return profile, schedule
