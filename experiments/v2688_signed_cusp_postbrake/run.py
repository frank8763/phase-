"""Compare the proposals from the exact observed full-brake endpoint."""
import hashlib
import math
import os
import sys

import numpy as np

from dispatch import DRIVE, EXP, NATIVE, OUT, PARENT, PRIOR, ROOT, load


def diagnosis_module():
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(EXP / PRIOR.name / "dispatch.py", "phase_v2688_prior_inputs")
        return load(EXP / PRIOR.name / "run.py", "phase_v2688_prior_diagnosis")
    finally:
        sys.modules["dispatch"] = previous


def main():
    assert sys.argv[1:] == ["postbrake", "saved"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        old = diagnosis_module()
        common = old.scoped(EXP / PARENT.name, "static_policy.py", "phase_v2688_frozen_signed_policy")
        runner = common.frozen_reference("run.py", "phase_v2688_reference")
        production = old.scoped(EXP / "v2669_vertical_rpccr_production_entry", "run.py", "phase_v2688_proposal")
        driver, dense, fixed, _ = runner.committed.reference.modules()
        sys.path.insert(0, str(driver.OLD))
        import policy
        import rpccr_planner

        folder = DRIVE / "vehicle"
        setup = base.read(folder / "SETUP.json")
        vehicle, _, _, _, commands, _ = runner.worker.prefix.recorded_vehicle(folder, setup, dense)
        assert len(commands) == 5440 and all(row[1:3] == [0., 0.] and not row[5] for row in commands[-2200:])
        for row in commands:
            vehicle.step(row[1], row[2], row[5])
        assert vehicle.count == 5440 and vehicle.maximum_ctrl_error <= 1e-8 and common.stopped(vehicle)
        packet = vehicle.scan()
        origin = fixed.live_origin(vehicle, packet["time"])
        initial = fixed.rpccr_pose.initial(origin)
        initial["state"][4] = origin["lateral_m_s"]
        state = np.ascontiguousarray(initial["state"], dtype=np.float64)
        memory = np.r_[initial["last_ctrl"], initial["integral"]]
        task = base.read(common.QUALIFICATION / common.KEY / "TASK.json")
        gear, start, path = common.route_legs(task)[1]
        original = base.read(PRIOR / "drive/RESULT.json")
        cursor = original["route_index"] - start
        assert gear == -1 and 0 <= cursor < len(path) - 1
        goal, yaw = common.target_for(task, path, False)
        route = {**task, "path": path[cursor:].tolist(), "goal_xy": goal, "goal_yaw": yaw}
        public = runner.worker.public_setup(setup)
        limits, rates = np.asarray(public["limits"]), np.asarray(public["slew_per_second"])
        p = rpccr_planner.PARAMETERS
        params = np.asarray([p["gain_a"], p["steering_rate_b"], *p["steering_discrete"], *p["speed_discrete"],
                             *p["lateral_discrete"], p["curvature_speed_coefficient"]])
        field = policy.Gate(public).footprint
        distance = math.dist(vehicle.body()[:2], goal)
        output = OUT / "drive"
        output.mkdir()
        profiles = {}
        for label, adjusted in (("original", False), ("reverse_cusp_pose", True)):
            binary = PRIOR / "drive/reverse_cusp_pose.so" if adjusted else NATIVE.with_suffix(".so")
            identity = hashlib.sha256(binary.read_bytes()).hexdigest()
            assert identity == original["variants"][label]["binary_sha256"], label
            reply = production.propose(production.library(binary), public, route, origin, state, memory, limits, rates, params)
            prefix = common.signed_prefix(reply, -1, common.DURATIONS[0])
            certificates = old.evaluate(runner, common, fixed, policy, field, public, initial, prefix, distance, goal, yaw)
            profiles[label] = {"profile": reply, "signed_prefix_native": len(prefix), "certificates": certificates}
        base.record.save(output / "RESULT.json", base.record.transport.encoded({"completed": True, "native_tick": vehicle.count,
            "measured_cusp_distance_m": distance, "bound_scan_sha256": common.observation_hash(packet), "variants": profiles,
            "new_physical_steps": 0, "new_formal_assignments": 0, "solver_calls": len(profiles)}))


if __name__ == "__main__":
    main()
