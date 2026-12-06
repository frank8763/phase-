"""Test the same stopped-root forward gate with archived method-specific states."""
import hashlib
import math
import os
import sys
import time

import numpy as np

from dispatch import ARMS, EXP, OUT, PRIOR_PROFILE, ROOT, load

STOP = 2200
DURATIONS = (320, 160, 80, 40, 20, 5)


def scoped(folder, filename, name):
    original = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py")
        return load(folder / filename, name)
    finally:
        sys.modules["dispatch"] = original


def first_forward(base):
    selected = base.read(PRIOR_PROFILE / "drive/RESULT.json")
    assert selected["predicted_arrival_and_full_brakes"]
    reverse, forward = selected["segments"]
    assert (reverse["gear"], forward["gear"]) == (-1, 1)
    commands = np.asarray(base.read(PRIOR_PROFILE / "drive/SIGNED_REQUESTS.json"))
    start = reverse["motion_native"] + STOP
    tail = commands[start:start + forward["motion_native"]]
    changed = np.flatnonzero((tail != tail[0]).any(axis=1))
    work = int(changed[0]) if len(changed) else len(tail)
    return tail[0].tolist(), work


def screen(base, runner, qualifier, native, modules, name, directory, tick, task, points, corner, manifest):
    import policy

    driver, dense, fixed, _ = modules
    summary = base.read(directory / "RESULT.json")
    assert summary["passed"] and summary["replay_error"] == 0.
    assert base.read(directory / "CAUSAL_AUDIT.json")["passed"]
    setup = base.read(directory / "vehicle/SETUP.json")
    vehicle, trace, _, packets, recorded, _ = runner.worker.prefix.recorded_vehicle(directory / "vehicle", setup, dense)
    assert all(row[1:3] == [0., 0.] and not row[5] for row in recorded[tick - STOP:tick])
    for row in recorded[:tick]:
        vehicle.step(row[1], row[2], row[5])
    assert vehicle.count == tick and vehicle.maximum_ctrl_error == 0.
    assert abs(trace["qvel"][tick - 50:tick, 5]).max() <= .03
    assert np.linalg.norm(trace["qvel"][tick - 50:tick, :2], axis=1).max() <= .03
    assert np.linalg.norm(vehicle.d.qvel[:2]) <= .003 and abs(vehicle.d.qvel[5]) <= .003
    assert np.max(np.abs(vehicle.adapter.last[2:])) <= 1e-10
    packet = vehicle.scan()
    assert packet == packets[tick // 5]
    x, y, yaw = vehicle.body()[:3]
    nose = np.array([math.cos(yaw), math.sin(yaw)])
    rear = np.array([x, y]) - .3 * nose
    cusp_distance = math.dist(rear, points[corner, :2])
    cusp_heading = abs(math.remainder(yaw - points[corner, 2], math.tau))
    start = corner + int(np.argmin(np.linalg.norm(points[corner:corner + 21, :2] - rear, axis=1)))
    goal = task["goal_xy"]
    route = {**task, "path": points[start:, :3].tolist(), "leg": points[start:, :3].tolist()}
    view = native.ControllerView(vehicle, packet, directory / "vehicle")
    public = runner.worker.public_setup(setup)
    field = policy.Gate(public).footprint
    root = fixed.live_origin(vehicle, packet["time"])
    seed = fixed.rpccr_pose.initial(root)
    seed["state"][4] = root["lateral_m_s"]
    stop = np.zeros((STOP, 2))

    def certify(command, length):
        model = runner.committed.control.predictor(fixed, runner.worker.exact, public, seed)
        requests = np.vstack((np.broadcast_to(command, (length, 2)), stop))
        proof, poses = runner.certify(model, requests, 1, field, policy, public)
        displacement = float((poses[-1, :2] - poses[0, :2]) @ nose)
        goal_progress = math.dist(poses[0, :2], goal) - math.dist(poses[-1, :2], goal)
        return {"motion_native": length, "complete_stop_native": STOP, "forward_displacement_m": displacement,
                "goal_progress_m": goal_progress, "proof": proof,
                "eligible": proof["admitted"] and displacement >= .01 and goal_progress >= .005}

    hold = certify([0., 0.], 0)
    diagnostic = [certify([.04, 0.], length) for length in DURATIONS] if hold["proof"]["admitted"] else []
    result = {"stopped_root": tick, "body": list(vehicle.body()), "cusp_distance_m": cusp_distance,
              "cusp_heading_error_rad": cusp_heading, "passed_old_cusp_rule": cusp_distance <= .10 and cusp_heading <= .15,
              "standalone_brake": hold, "shared_probe": diagnostic, "attempts": [], "selected": None}
    if not hold["proof"]["admitted"]:
        return result
    folder = OUT / "solvers" / name
    folder.mkdir(parents=True)
    for index in range(12 if name == "mppi" else 1):
        began = time.monotonic()
        limit = 320
        try:
            if name == "rpccr":
                pair, limit = first_forward(base)
                response = {"status": 0, "command": pair, "source": "frozen_native_plan"}
            elif name == "rpp":
                response = qualifier.rpp(driver, view, route, manifest, folder)
            elif name == "dwa-signed":
                response = qualifier.dwa(driver, view, route, manifest, True)
            else:
                response = qualifier.mppi(driver, view, route, manifest, folder)
        except RuntimeError as error:
            response = {"status": None, "command": None, "error": str(error)}
        row = {"attempt": index, "wall_s": time.monotonic() - began, "reply": response, "certificates": []}
        result["attempts"].append(row)
        pair = response.get("command")
        if (response.get("status") != 0 or not pair or not all(map(math.isfinite, pair))
            or not (.005 <= pair[0] <= .10000001 and abs(pair[1]) <= pair[0] / 1.32 + 1e-8)):
            continue
        speed = min(.1, pair[0])
        pair = [speed, float(np.clip(pair[1], -speed / 1.32, speed / 1.32))]
        for length in DURATIONS:
            if length > limit:
                continue
            certificate = certify(pair, length)
            row["certificates"].append(certificate)
            if certificate["eligible"]:
                result["selected"] = {"attempt": index, "command": pair, **certificate}
                return result
    return result


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for file, sha in manifest.items():
            assert hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == sha, file
        runner = scoped(EXP / "v2637_staggered_signed_reference_physical", "run.py", "v2661_reference")
        qualifier = scoped(EXP / "v2644_staggered_signed_native_entry", "run.py", "v2661_native_methods")
        native = scoped(EXP / "v2469_dynamic_native_proposal_binding", "run.py", "v2661_vehicle_view")
        modules = runner.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        task = base.read(runner.NATIVE / "staggered_partition/TASK.json")
        points = np.asarray(task["signed_path"])
        reverse = int(np.flatnonzero(points[:, 3] == -1)[0]) - 1
        corner = reverse + int(np.flatnonzero(points[reverse + 1:, 3] == 1)[0])
        outputs = {name: screen(base, runner, qualifier, native, modules, name, directory, tick, task, points, corner, manifest)
                   for name, (directory, tick) in ARMS.items()}
        assert all(not row["passed_old_cusp_rule"] for row in outputs.values())
        drive = OUT / "drive"
        drive.mkdir()
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "completed": True, "methods": outputs, "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
