"""Diagnose two native bottlenecks without creating new physical samples."""
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

from dispatch import EXP, HERE, OUT, PRIOR, REFERENCE, ROOT, load


def scoped(folder, filename, alias):
    original = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py")
        return load(folder / filename, alias)
    finally:
        sys.modules["dispatch"] = original


def predictor(runner, fixed, vehicle, public):
    root = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
    initial = fixed.rpccr_pose.initial(root)
    initial["state"][4] = root["lateral_m_s"]
    return runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)


def certify(runner, modules, vehicle, setup, command, duration):
    import policy

    public = runner.worker.public_setup(setup)
    gear = 1 if command[0] >= 0 else -1
    field = policy.Gate(public).footprint
    requests = np.vstack((np.broadcast_to(command, (duration, 2)), np.zeros((runner.STOP, 2))))
    model = predictor(runner, modules[2], vehicle, public)
    proof, locations = runner.certify(model, requests, gear, field, policy, public)
    yaw = locations[0, 2]
    displacement = (locations[-1, :2] - locations[0, :2]) @ np.asarray([math.cos(yaw), math.sin(yaw)])
    return {**proof, "displacement_along_root_heading_m": float(displacement)}


def mppi_comparison(runner, qualifier, modules, view, vehicle, setup, task, goal, gear, expected, manifest, folder):
    driver = modules[0]
    schedule = (("mission_suffix", "current_gear_leg", "current_gear_leg", "mission_suffix"),
                ("current_gear_leg", "mission_suffix", "mission_suffix", "current_gear_leg")) * 3
    routes = {"mission_suffix": task["path"], "current_gear_leg": task["leg"]}
    prior_digests = {row["costmap_sha256"] for row in expected}
    assert len(prior_digests) == 1
    trials = []
    certificates = {}
    for block, order in enumerate(schedule):
        for kind in order:
            start = time.monotonic()
            try:
                raw = qualifier.mppi(driver, view, {**task, "path": routes[kind], "goal_xy": goal}, manifest, folder)
            except RuntimeError as error:
                raw = {"status": None, "error": str(error), "command": None}
            trial = {"route": kind, "block": block, "elapsed_s": time.monotonic() - start, "native": raw}
            if "costmap_sha256" in raw:
                assert raw["costmap_sha256"] in prior_digests
            command = raw.get("command")
            if command:
                speed, yaw = command
                domain = (all(map(math.isfinite, command)) and abs(speed) <= .10000001
                          and abs(yaw) <= abs(speed) / 1.32 + 1e-8)
                trial["in_domain"] = domain
                trial["expected_gear"] = gear * speed >= .005
                if domain and abs(speed) >= .005:
                    key = str(command)
                    if key not in certificates:
                        certificates[key] = certify(runner, modules, vehicle, setup, command, 320)
                    trial["proof"] = certificates[key]
            trials.append(trial)
    counts = {}
    for kind in routes:
        subset = [row for row in trials if row["route"] == kind]
        counts[kind] = {"queries": len(subset), "status_ok": sum(row["native"]["status"] == 0 for row in subset),
                        "zero_pairs": sum(row["native"]["command"] == [0., 0.] for row in subset),
                        "signed_progress": sum(row.get("expected_gear", False) for row in subset),
                        "qualified_signed_progress": sum(row.get("expected_gear", False)
                            and row.get("proof", {}).get("admitted", False) for row in subset)}
    return {"counts": counts, "trials": trials, "identical_native_costmap_sha256": next(iter(prior_digests))}


def rpccr_comparison(runner, modules, view, vehicle, setup, task, folder):
    source_tool = load(HERE / "search.py", "v2646_priority_source")
    old_planner = EXP / "v2281_strong_common_comparison/rpccr_planner.py"
    sys.path.insert(0, str(old_planner.parent))
    import rpccr_planner
    pose_path = np.asarray(task["path"], dtype=np.float64)
    body_path = pose_path.copy()
    body_path[:, 0] += .3 * np.cos(body_path[:, 2])
    body_path[:, 1] += .3 * np.sin(body_path[:, 2])
    binding, hashes = source_tool.binding(old_planner.parent / "rpccr_search_v1.cpp", folder, body_path)
    previous_library = rpccr_planner.library
    rpccr_planner.library = lambda: binding
    try:
        from rpccr_bridge import LiveRPCCR

        packet = {"native_tick": vehicle.count, "sim_time": view.d.time, "body": view.body()}
        measured = LiveRPCCR._packet(view, packet)
        archive = PRIOR / "solvers/reverse_entry/profile/RPCCR_LIVE_INPUTS.json"
        original, = runner.read(archive)
        for field in ("native_tick", "body", "steering", "controller_memory"):
            assert measured[field] == original[field], field
        scan_hash = hashlib.sha256(json.dumps(view.scan(), sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        assert scan_hash == original["scan_sha256"]
        began = time.monotonic()
        outcome = rpccr_planner.construct(setup, measured, None, task["goal_xy"],
                                         wall_s=60., max_expansions=300000)
        outcome["measured_wall_s"] = time.monotonic() - began
    finally:
        rpccr_planner.library = previous_library
    baseline = runner.read(PRIOR / "solvers/reverse_entry/profile/RPCCR_LIVE_PROFILE_REJECTION.json")
    assert baseline["root_native_tick"] == vehicle.count and baseline["terminated_by_wall"]
    assert baseline["original_goal"] == task["goal_xy"]
    first = None
    if outcome["passed"] and outcome["actions"][0]["kind"] == "move":
        action = outcome["actions"][0]
        command = [float(action["speed"]), float(action["speed"] * math.tan(action["target"]) / .6)]
        first = {"command": command, "native_ticks": action["ticks"], "direction": action["gear"],
                 "complete_brake": certify(runner, modules, vehicle, setup, command, action["ticks"])}
    arrays = {key: np.asarray(outcome.pop(key)) for key in
              ("state_path", "predicted_actuator_controls", "planned_body_requests") if key in outcome}
    if arrays:
        output = folder / "RPCCR_RECONSTRUCTED_PROFILE.npz"
        np.savez_compressed(output, **arrays)
        hashes["reconstructed_profile_sha256"] = hashlib.sha256(output.read_bytes()).hexdigest()
    return {"original": baseline, "priority": outcome, "first_action": first, "frozen_build": hashes}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for path, sha in manifest.items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        runner = scoped(EXP / "v2637_staggered_signed_reference_physical", "run.py", "v2646_reference")
        qualifier = scoped(EXP / PRIOR.name, "run.py", "v2646_native_qualified")
        native = scoped(EXP / "v2469_dynamic_native_proposal_binding", "run.py", "v2646_view")
        modules = runner.committed.reference.modules()
        driver, dense, _, _ = modules
        sys.path.insert(0, str(driver.OLD))
        archive = REFERENCE / "vehicle"
        setup = runner.read(archive / "SETUP.json")
        vehicle, _, _, _, commands, _ = runner.worker.prefix.recorded_vehicle(archive, setup, dense)
        task = runner.read(runner.NATIVE / "staggered_partition/TASK.json")
        signed = np.asarray(task["signed_path"])
        reverse = int(np.flatnonzero(signed[:, 3] == -1)[0]) - 1
        forward = reverse + int(np.flatnonzero(signed[reverse + 1:, 3] == 1)[0])
        prior = runner.read(PRIOR / "drive/RESULT.json")
        data = {}
        for tick, start, end, name, gear in ((0, 0, reverse, "initial", 1),
                                             (3410, reverse, forward, "reverse_entry", -1)):
            while vehicle.count < tick:
                row = commands[vehicle.count]
                vehicle.step(row[1], row[2], row[5])
            assert vehicle.maximum_ctrl_error == 0.
            folder = OUT / "solvers" / name
            folder.mkdir(parents=True)
            view = native.ControllerView(vehicle, vehicle.scan(), folder)
            route = {**task, "path": signed[start:, :3].tolist(), "leg": signed[start:end + 1, :3].tolist()}
            expected = prior["roots"][name]["returns"]["MPPI"]
            data[name] = {"MPPI": mppi_comparison(runner, qualifier, modules, view, vehicle, setup, route,
                                                  task["goal_xy"], gear, expected, manifest, folder)}
            if gear < 0:
                data[name]["RP-CCR"] = rpccr_comparison(runner, modules, view, vehicle, setup, route, folder)
        drive = OUT / "drive"
        drive.mkdir()
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "completed": True, "roots": data, "new_physical_steps": 0, "new_replays": 0,
            "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
