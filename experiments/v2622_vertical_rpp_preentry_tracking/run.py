"""Compare path tracking laws from the same archived measured stop."""
import hashlib
import itertools
import json
import math
import os
import sys

import numpy as np

from dispatch import CAP, EXP, FIRST, GEOMETRY, OUT, PARENT, RESPONSE_LENGTHS, ROOT, ROOT_NATIVE, SPEEDS, STOP, load


class AxleTracker:
    """Project the rear axle to the route and use local curvature feedforward."""

    def __init__(self, path, speed, response_length):
        path = np.asarray(path)
        self.starts = path[:-1, :2]
        self.vectors = np.diff(path[:, :2], axis=0)
        self.lengths = np.linalg.norm(self.vectors, axis=1)
        assert (self.lengths > 0.).all()
        self.arc = np.r_[0., np.cumsum(self.lengths)]
        self.yaw = np.unwrap(path[:, 2])
        self.cursor = 0
        self.speed, self.response_length = speed, response_length
        self.max_lateral = 0.

    def request(self, state):
        x, y, yaw = state[:3]
        rear = np.array([x - .30 * math.cos(yaw), y - .30 * math.sin(yaw)])
        begin = max(0, self.cursor - 2)
        end = min(len(self.lengths), self.cursor + 15)
        lengths = self.lengths[begin:end]
        vectors = self.vectors[begin:end]
        starts = self.starts[begin:end]
        offsets = rear - starts
        fractions = np.clip(np.einsum("ij,ij->i", offsets, vectors) / (lengths * lengths), 0., 1.)
        residual = offsets - fractions[:, None] * vectors
        local = int(np.argmin(np.einsum("ij,ij->i", residual, residual)))
        index = begin + local
        self.cursor = max(self.cursor, index)

        distance = self.arc[index] + fractions[local] * lengths[local]
        tangent = float(np.interp(distance, self.arc, self.yaw))
        cross_track = float(residual[local] @ np.array([-math.sin(tangent), math.cos(tangent)]))
        self.max_lateral = max(self.max_lateral, abs(cross_track))
        heading_error = math.remainder(tangent - yaw, math.tau)
        left = max(0., distance - .06)
        right = min(self.arc[-1], distance + .10)
        feedforward = (np.interp(right, self.arc, self.yaw) - np.interp(left, self.arc, self.yaw)) / (right - left)
        length = self.response_length
        curvature = feedforward + 1.4 * heading_error / length - .55 * cross_track / (length * length)
        return self.speed, float(self.speed * np.clip(curvature, -1 / 1.32, 1 / 1.32))


def track(tracker, committed, worker, fixed, public, initial, task):
    predictor = committed.control.predictor(fixed, worker.exact, public, initial)
    states, controls, commands = [predictor.state.copy()], [], []
    normal = CAP
    request = (0., 0.)
    for tick in range(CAP + STOP):
        if tick >= normal:
            request = (0., 0.)
        elif tick % 5 == 0:
            x, y, yaw = predictor.state[:3]
            heading = abs(math.remainder(yaw - task["goal_yaw"], math.tau))
            if math.dist((x, y), task["goal_xy"]) <= task["pose_stop_radius_m"] and heading <= .15:
                normal = tick
                request = (0., 0.)
            else:
                request = tracker.request(predictor.state)
        state, control = predictor.step(*request)
        states.append(state)
        controls.append(control)
        commands.append(request)
        if tick + 1 == normal + STOP:
            break
    return np.asarray(states), np.asarray(controls), np.asarray(commands), normal


def screen(worker, modules):
    driver, dense, fixed, _ = modules
    read, committed = worker.read, worker.committed
    drive = PARENT / "drive"
    folder = drive / "vehicle"
    setup = read(folder / "SETUP.json")
    public = worker.public_setup(setup)
    saved, trace, _, packets, commands, _ = worker.prefix.recorded_vehicle(folder, setup, dense)
    assert len(commands) == ROOT_NATIVE and read(drive / "RESULT.json")["passed"]
    for command in commands:
        if saved.count % 5 == 0:
            saved.scan()
        saved.step(command[1], command[2], command[5])
    packet = saved.scan()
    assert packet == packets[-1] and packet["time"] == trace["time"][-1]
    assert saved.maximum_ctrl_error == 0.
    assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03

    expected = read(FIRST / "drive/RESULT.json")
    task = read(GEOMETRY / "drive/RESULT.json")["forward_search"]["task"]
    before = math.dist(saved.body()[:2], task["goal_xy"])
    assert abs(before - expected["root_goal_distance_m"]) <= 1e-10

    import policy

    actor = committed.reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"], public)
    _, history, fault = committed.control.geometry_screen.phase_history(actor, saved.sensor_rows)
    assert fault is None
    epoch = packet["time"]
    ages = np.arange(CAP + STOP + 1) * committed.shared.DT
    envelopes = committed.shared.hull(actor, history, epoch, ages, worker.periodic, policy.union_belief)
    lower, upper = envelopes[expected["envelope"]]
    root = fixed.live_origin(saved, epoch)
    field = policy.Gate(public).footprint
    brake, _ = committed.zero_proof(fixed.ProductionGate(public), policy, field, root,
                                    (lower[:STOP + 1], upper[:STOP + 1]))
    assert brake == expected["standalone_brake"] and brake["admitted"]
    initial = fixed.rpccr_pose.initial(root)
    initial["state"][4] = root["lateral_m_s"]

    def measure(states, controls, requests, normal):
        assert states.shape == (normal + STOP + 1, 8) and np.all(requests[-STOP:] == 0.)
        legal = committed.control.legal_state(states, controls, initial["last_ctrl"], public)
        static = policy.pose_values(field, states[:, :3]) - committed.shared.GEOMETRY_PADDING
        proof, _ = committed.certificate(policy, field, states[:, :3], (lower[:len(states)], upper[:len(states)]),
                                         saved.count, legal, float(static.min()))
        proof["controls_sha256"] = committed.digest(controls)
        terminal = states[-1]
        distance = math.dist(terminal[:2], task["goal_xy"])
        heading = abs(math.remainder(terminal[2] - task["goal_yaw"], math.tau))
        speed = float(np.linalg.norm(terminal[3:5]))
        return {"proof": proof, "motion_native": normal, "remaining_m": distance, "heading_error_rad": heading,
                "terminal_speed_m_s": speed, "worst_static_native_offset": int(static.argmin()),
                "requests_sha256": committed.digest(requests),
                "strict_terminal": bool(proof["admitted"] and distance <= .45 and heading <= .15 and speed <= .03)}

    states, controls, _, requests, normal = committed.control.route(
        fixed, worker.exact, public, initial, driver, task, range(CAP + STOP), "reference")
    comparison = measure(states, controls, np.asarray(requests), normal)
    candidates, schedules = [], []
    for speed, length in itertools.product(SPEEDS, RESPONSE_LENGTHS):
        tracker = AxleTracker(task["path"], speed, length)
        states, controls, requests, normal = track(tracker, committed, worker, fixed, public, initial, task)
        value = measure(states, controls, requests, normal)
        value.update(speed_m_s=speed, response_length_m=length, max_axle_cross_track_m=tracker.max_lateral)
        candidates.append(value)
        schedules.append(requests)

    truth = worker.exact.actor_at(setup["actor"], epoch + ages)
    gaps = np.maximum(0., np.maximum(lower - truth, truth - upper)).max(axis=1)
    for row in (*candidates, comparison):
        row["actor_coverage_gap_m"] = float(gaps[:row["motion_native"] + STOP + 1].max())
    eligible = [index for index, row in enumerate(candidates)
                if row["strict_terminal"] and row["actor_coverage_gap_m"] <= 1e-7]
    selected = min(eligible, key=lambda i: (candidates[i]["motion_native"], candidates[i]["max_axle_cross_track_m"]),
                   default=None)
    if selected is not None:
        (OUT / "drive/SELECTED_REQUESTS.json").write_text(json.dumps(schedules[selected].tolist(), separators=(",", ":")) + "\n")
    return {
        "completed": True, "root_native": ROOT_NATIVE, "root_goal_distance_m": before,
        "standalone_brake": brake, "original_shared_follower": comparison, "candidates": candidates,
        "selected": candidates[selected] if selected is not None else None,
        "physical_authority": False, "new_physical_steps": 0, "new_formal_assignments": 0,
    }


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
        result = screen(worker, worker.committed.reference.modules())
        base.record.save(output, base.record.transport.encoded(result))


if __name__ == "__main__":
    main()
