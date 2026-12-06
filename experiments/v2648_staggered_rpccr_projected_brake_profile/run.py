"""Verify the guided native schedule against the common static contract."""
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EXP, OUT, PRIOR, REFERENCE, ROOT, load

STOP = 2200


def parent():
    source = EXP / "v2637_staggered_signed_reference_physical"
    original = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py")
        return load(source / "run.py", "v2648_reference")
    finally:
        sys.modules["dispatch"] = original


def spans(actions):
    batches, moving, orig = [], [], []
    gear = None
    for action in actions:
        length = action["ticks"]
        if action["kind"] == "wait":
            assert length == 200 and moving
            orig.extend([(0., 0.)] * length)
            batches.append((gear, np.asarray(moving, dtype=float)))
            moving, gear = [], None
        else:
            assert action["kind"] == "move" and gear in (None, action["gear"])
            gear = action["gear"]
            speed = action["speed"]
            turn = float(speed * math.tan(action["target"]) / .6)
            assert gear * speed > 0
            limit = abs(speed) / 1.32
            projected = float(np.clip(turn, -limit, limit))
            moving.extend([(speed, projected)] * length)
            orig.extend([(speed, turn)] * length)
    assert not moving and batches
    return batches, np.asarray(orig, dtype=float)


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for path, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        runner = parent()
        driver, dense, fixed, _ = runner.committed.reference.modules()
        sys.path.insert(0, str(driver.OLD))
        import policy

        folder = REFERENCE / "vehicle"
        setup = runner.read(folder / "SETUP.json")
        vehicle, _, _, _, commands, _ = runner.worker.prefix.recorded_vehicle(folder, setup, dense)
        task = runner.read(runner.NATIVE / "staggered_partition/TASK.json")
        screened = runner.read(PRIOR / "drive/RESULT.json")["roots"]["reverse_entry"]["RP-CCR"]
        assert screened["priority"]["passed"]
        root_native = screened["original"]["root_native_tick"]
        for row in commands[:root_native]:
            vehicle.step(row[1], row[2], row[5])
        assert vehicle.count == root_native and vehicle.maximum_ctrl_error == 0.
        packet = vehicle.scan()
        root = fixed.live_origin(vehicle, packet["time"])
        initial = fixed.rpccr_pose.initial(root)
        initial["state"][4] = root["lateral_m_s"]
        public = runner.worker.public_setup(setup)
        field = policy.Gate(public).footprint

        def start(state):
            return runner.committed.control.predictor(fixed, runner.worker.exact, public, state)

        model = start(initial)
        batches, old_requests = spans(screened["priority"]["actions"])
        profile = PRIOR / "solvers/reverse_entry/RPCCR_RECONSTRUCTED_PROFILE.npz"
        with np.load(profile, allow_pickle=False) as saved:
            old = saved["planned_body_requests"]
            assert old.shape == (len(old_requests), 3) and not np.any(old[:, 2])
            assert np.array_equal(old[:, :2], old_requests)
            native_terminal = saved["state_path"][-1, :3].tolist()
        stop = np.zeros((STOP, 2))

        def measure(point):
            x, y, yaw = point[:3]
            return {"terminal_distance_m": math.dist((x, y), task["goal_xy"]),
                    "terminal_heading_rad": abs(math.remainder(yaw - task["goal_yaw"], math.tau)),
                    "terminal_pose": [float(x), float(y), float(yaw)]}

        outcomes, schedule = [], []
        for gear, moving in batches:
            requests = np.vstack((moving, stop))
            proof, points = runner.certify(model, requests, gear, field, policy, public)
            outcome = {"gear": gear, "motion_native": len(moving), "stop_native": STOP,
                       "proof": proof, **measure(points[-1])}
            outcomes.append(outcome)
            if not proof["admitted"]:
                break
            schedule.extend(requests.tolist())
        projected_ticks = int(np.count_nonzero(abs(old_requests[:, 1]) > abs(old_requests[:, 0]) / 1.32 + 1e-12))
        baseline = {"native_turn_rates_projected": projected_ticks, "original_200_stop_end": measure(native_terminal), "full_brakes_end": measure(model.state),
                    "all_segments_admitted": len(outcomes) == len(batches) and all(row["proof"]["admitted"] for row in outcomes)}
        correction = None
        trials = []
        if baseline["all_segments_admitted"] and not (
            baseline["full_brakes_end"]["terminal_distance_m"] <= .45
            and baseline["full_brakes_end"]["terminal_heading_rad"] <= .15
        ):
            snapshot = {"state": model.state.copy(), "last_ctrl": model.adapter.last.copy(),
                        "integral": model.adapter.integral}
            remainder = math.remainder(task["goal_yaw"] - model.state[2], math.tau)
            for speed in (.04, -.04, .06, -.06):
                gear = 1 if speed > 0 else -1
                command = (speed, math.copysign(abs(speed) / 1.32, remainder))
                for length in (160, 320, 480, 640):
                    request = np.vstack((np.broadcast_to(command, (length, 2)), stop))
                    proof, points = runner.certify(start(snapshot), request, gear, field, policy, public)
                    endpoint = measure(points[-1])
                    row = {"gear": gear, "motion_native": length, "stop_native": STOP,
                           "command": command, "proof": proof, **endpoint}
                    row["qualified"] = (proof["admitted"] and endpoint["terminal_distance_m"] <= .40
                                        and endpoint["terminal_heading_rad"] <= .12)
                    trials.append(row)
            eligible = [row for row in trials if row["qualified"]]
            if eligible:
                correction = min(eligible, key=lambda row: (row["motion_native"], row["terminal_heading_rad"]))
                outcomes.append(correction)
                schedule.extend([list(correction["command"])] * correction["motion_native"] + stop.tolist())

        terminal = outcomes[-1]
        admitted = (baseline["all_segments_admitted"] and terminal["terminal_distance_m"] <= .45
                    and terminal["terminal_heading_rad"] <= .15)
        drive = OUT / "drive"
        drive.mkdir()
        if admitted:
            (drive / "SIGNED_REQUESTS.json").write_text(json.dumps(schedule, separators=(",", ":")) + "\n")
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "completed": True, "root_native": root_native, "predicted_arrival_and_full_brakes": admitted,
            "baseline": baseline, "segments": outcomes, "correction": correction, "correction_trials": trials,
            "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
