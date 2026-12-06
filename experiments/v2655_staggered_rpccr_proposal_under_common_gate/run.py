"""Generate one native proposal and independently verify it in the common predictor."""
import ctypes
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EXP, GUIDED, HERE, OUT, PRIOR, REFERENCE, ROOT, load

STOP = 2200


def parent():
    source = EXP / "v2637_staggered_signed_reference_physical"
    original = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py")
        return load(source / "run.py", "v2655_original_reference")
    finally:
        sys.modules["dispatch"] = original


def make_plan(actions):
    by_gear, pending = [], []
    gear = None
    cap = math.atan(.6 / 1.32)
    targets = np.linspace(-cap, cap, 5)
    for action, ticks, _ in actions:
        action, ticks = int(action), int(ticks)
        if action == 10:
            assert ticks == STOP and pending
            by_gear.append((gear, np.asarray(pending)))
            pending, gear = [], None
            continue
        next_gear = 1 if action < 5 else -1
        assert gear in (None, next_gear)
        gear = next_gear
        speed = .08 if gear > 0 else -.03
        turn = speed * math.tan(targets[action % 5]) / .6
        assert abs(turn) <= abs(speed) / 1.32 + 1e-12
        pending.extend([(speed, turn)] * ticks)
    if pending:
        by_gear.append((gear, np.asarray(pending)))
    return by_gear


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
        import rpccr_planner
        import policy

        known = REFERENCE / "vehicle"
        setup = runner.read(known / "SETUP.json")
        public = runner.worker.public_setup(setup)
        vehicle, _, _, _, commands, _ = runner.worker.prefix.recorded_vehicle(known, setup, dense)
        task = runner.read(runner.NATIVE / "staggered_partition/TASK.json")
        rejected = runner.read(PRIOR / "drive/RESULT.json")
        root_tick = rejected["root_native"]
        assert root_tick == 3410 and not rejected["predicted_arrival_and_full_brakes"]
        for row in commands[:root_tick]:
            vehicle.step(row[1], row[2], row[5])
        assert vehicle.count == root_tick and vehicle.maximum_ctrl_error == 0.
        packet = fixed.live_origin(vehicle, vehicle.scan()["time"])
        initial = fixed.rpccr_pose.initial(packet)
        initial["state"][4] = packet["lateral_m_s"]

        output = OUT / "solvers"
        output.mkdir()
        binary = GUIDED / "solvers/RPCCR_COMMON_ALLOCATOR_SEARCH.so"
        lib = ctypes.CDLL(str(binary))
        array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
        lib.search.argtypes = [array, array, array, array, array, array, ctypes.c_int,
                               array, ctypes.c_int, array, ctypes.c_int, ctypes.c_double,
                               ctypes.c_double, array, array, ctypes.c_int, ctypes.c_double,
                               ctypes.c_double, ctypes.c_int, array, ctypes.POINTER(ctypes.c_int), array]
        lib.search.restype = ctypes.c_int
        hashes = {"archived_proposal_binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest()}
        route = np.asarray(task["signed_path"], dtype=np.float64)
        reverse_start = int(np.flatnonzero(route[:, 3] == -1)[0]) - 1
        route = np.ascontiguousarray(route[reverse_start:, :3])
        route[:, 0] += .3 * np.cos(route[:, 2])
        route[:, 1] += .3 * np.sin(route[:, 2])
        rectangles = np.ascontiguousarray(public["known"]["known_rectangles"], dtype=np.float64)
        circles = np.ascontiguousarray(public["known"]["known_circles"], dtype=np.float64)
        p = rpccr_planner.PARAMETERS
        params = np.asarray([p["gain_a"], p["steering_rate_b"], *p["steering_discrete"], *p["speed_discrete"],
                             *p["lateral_discrete"], p["curvature_speed_coefficient"]])
        limits, rates = np.asarray(public["limits"]), np.asarray(public["slew_per_second"])
        memory = np.r_[initial["last_ctrl"], initial["integral"]]
        actions, stats, count = np.zeros((1000, 3)), np.zeros(5), ctypes.c_int()
        state = np.ascontiguousarray(initial["state"], dtype=np.float64)
        assert state.shape == (8,) and np.isfinite(state).all()
        code = lib.search(state, memory, limits, rates, params, rectangles, len(rectangles),
                          circles, len(circles), np.zeros((2, 16)), 0, .025, packet["sim_time"],
                          np.asarray(task["goal_xy"]), route, len(route), task["goal_yaw"], 60., 300000,
                          actions, ctypes.byref(count), stats)
        batches = make_plan(actions[:count.value]) if code in (0, 4) else []
        field = policy.Gate(public).footprint
        model = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
        segments, schedule = [], []
        for gear, moving in batches:
            requests = np.vstack((moving, np.zeros((STOP, 2))))
            proof, poses = runner.certify(model, requests, gear, field, policy, public)
            terminal = poses[-1]
            segments.append({"gear": gear, "motion_native": len(moving), "stop_native": STOP, "proof": proof,
                             "terminal_distance_m": math.dist(terminal[:2], task["goal_xy"]),
                             "terminal_heading_rad": abs(math.remainder(terminal[2] - task["goal_yaw"], math.tau))})
            if not proof["admitted"]:
                break
            schedule.extend(requests.tolist())
        eligible = bool(code == 0 and segments and len(segments) == len(batches)
                        and all(row["proof"]["admitted"] for row in segments)
                        and segments[-1]["terminal_distance_m"] <= .45 and segments[-1]["terminal_heading_rad"] <= .15)
        drive = OUT / "drive"
        drive.mkdir()
        if eligible:
            (drive / "SIGNED_REQUESTS.json").write_text(json.dumps(schedule, separators=(",", ":")) + "\n")
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "completed": True, "root_native": root_tick, "predicted_arrival_and_full_brakes": eligible,
            "native_return_code": code, "expanded": int(stats[0]), "search_wall_s": stats[1],
            "modeled_closest_m": stats[2], "generated": int(stats[3]), "rejected": int(stats[4]),
            "controls": actions[:count.value].astype(int).tolist(), "segments": segments, "build": hashes,
            "approximate_proposal_only": True,
            "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
