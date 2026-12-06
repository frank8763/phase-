"""Compare the production proposal's terminal predicates on the same root."""
import hashlib
import json
import math
import os
import subprocess
import sys

import numpy as np

from dispatch import DRIVE, EXP, NATIVE, OUT, PARENT, ROOT, load


def scoped(folder, filename, name):
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py", f"{name}_inputs")
        return load(folder / filename, name)
    finally:
        sys.modules["dispatch"] = previous


def replace_once(source, before, after):
    assert source.count(before) == 1, before
    return source.replace(before, after)


def build(output, label, correct_gear, cusp_pose):
    if not (correct_gear or cusp_pose):
        return NATIVE.with_suffix(".so")
    source = NATIVE.with_suffix(".cpp").read_text()
    if correct_gear:
        source = replace_once(source, "distance+.08<=.45&&node.gear>=0", "distance+.08<=.45&&node.gear<0")
    if cusp_pose:
        source = replace_once(source, "std::hypot(end[0]-goal[0],end[1]-goal[1])+.08<=.45",
                              "std::hypot(end[0]-goal[0],end[1]-goal[1])<=.07")
        source = replace_once(source, "std::abs(std::remainder(end[2]-goal_yaw,2*pi))<=.15",
                              "std::abs(std::remainder(end[2]-goal_yaw,2*pi))<=.12")
    path = output / f"{label}.cpp"
    binary = output / f"{label}.so"
    path.write_text(source)
    subprocess.run(["/usr/bin/g++", "-std=c++17", "-O3", "-fPIC", "-shared", str(path), "-o", str(binary)],
                   check=True, timeout=90)
    return binary


def evaluate(runner, common, fixed, geometry, field, public, initial, prefix, current, goal, yaw):
    tests = []
    for duration in common.DURATIONS:
        if duration > len(prefix):
            continue
        predictor = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
        wanted = np.vstack((prefix[:duration], np.zeros((2200, 2))))
        proof, poses = runner.certify(predictor, wanted, -1, field, geometry, public)
        terminal = poses[-1]
        distance = math.dist(terminal[:2], goal)
        heading = abs(math.remainder(terminal[2] - yaw, math.tau))
        tests.append({"duration": duration, "proof": proof, "progress_m": current - distance,
                      "terminal_distance_m": distance, "terminal_heading_rad": heading,
                      "selected_by_original_gate": bool(proof["admitted"] and (current - distance >= .005
                          or (distance <= .07 and heading <= .12)))})
    return tests


def main():
    assert sys.argv[1:] == ["cusp", "saved"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        common = scoped(EXP / PARENT.name, "static_policy.py", "phase_v2686_frozen_signed_policy")
        runner = common.frozen_reference("run.py", "phase_v2686_frozen_reference")
        production = scoped(EXP / "v2669_vertical_rpccr_production_entry", "run.py", "phase_v2686_production_proposal")
        modules = runner.committed.reference.modules()
        driver, dense, fixed, _ = modules
        sys.path.insert(0, str(driver.OLD))
        import policy
        import rpccr_planner

        folder = DRIVE / "vehicle"
        setup = base.read(folder / "SETUP.json")
        vehicle, _, _, _, commands, _ = runner.worker.prefix.recorded_vehicle(folder, setup, dense)
        rows = [json.loads(line) for line in (DRIVE / "NATIVE_REPLIES.jsonl").read_text().splitlines()]
        archived = rows[-1]
        assert archived["native"] == 3240 and archived["response"]["profile"]["actions"] == [[10, 2200, 2200]]
        for row in commands[:archived["native"]]:
            vehicle.step(row[1], row[2], row[5])
        packet = vehicle.scan()
        assert common.observation_hash(packet) == archived["observation_sha256"]
        assert vehicle.maximum_ctrl_error <= 1e-8
        task = base.read(common.QUALIFICATION / common.KEY / "TASK.json")
        gear, start, path = common.route_legs(task)[1]
        assert gear == -1 and 0 <= archived["route_index"] - start < len(path) - 1
        goal, yaw = common.target_for(task, path, False)
        route = {**task, "path": path[archived["route_index"] - start:].tolist(), "goal_xy": goal, "goal_yaw": yaw}
        origin = fixed.live_origin(vehicle, packet["time"])
        initial = fixed.rpccr_pose.initial(origin)
        initial["state"][4] = origin["lateral_m_s"]
        state = np.ascontiguousarray(initial["state"], dtype=np.float64)
        memory = np.r_[initial["last_ctrl"], initial["integral"]]
        public = runner.worker.public_setup(setup)
        limits, rates = np.asarray(public["limits"]), np.asarray(public["slew_per_second"])
        p = rpccr_planner.PARAMETERS
        params = np.asarray([p["gain_a"], p["steering_rate_b"], *p["steering_discrete"], *p["speed_discrete"],
                             *p["lateral_discrete"], p["curvature_speed_coefficient"]])
        field = policy.Gate(public).footprint
        current = math.dist(vehicle.body()[:2], goal)
        output = OUT / "drive"
        output.mkdir()
        variants = {}
        for label, gear_only, pose_only in (("original", False, False), ("reverse", True, False),
                                            ("cusp_pose", False, True), ("reverse_cusp_pose", True, True)):
            binary = build(output, label, gear_only, pose_only)
            profile = production.propose(production.library(binary), public, route, origin, state, memory, limits, rates, params)
            if label == "original":
                previous = archived["response"]["profile"]
                assert {k: v for k, v in profile.items() if k != "elapsed_s"} == {k: v for k, v in previous.items() if k != "elapsed_s"}
            prefix = common.signed_prefix(profile, -1, common.DURATIONS[0])
            certificates = evaluate(runner, common, fixed, policy, field, public, initial, prefix, current, goal, yaw)
            variants[label] = {"profile": profile, "signed_prefix_native": len(prefix), "certificates": certificates,
                               "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest()}
        base.record.save(output / "RESULT.json", base.record.transport.encoded({"completed": True, "native_tick": vehicle.count,
            "route_index": archived["route_index"], "measured_cusp_distance_m": current, "variants": variants,
            "original_reproduced": True, "new_physical_steps": 0, "solver_calls": len(variants), "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
