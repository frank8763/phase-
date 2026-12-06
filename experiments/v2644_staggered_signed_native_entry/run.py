"""Compare native signed outputs at two common measured static roots."""
import ctypes
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EXP, GRID, OUT, REFERENCE, ROOT, load


def staggered_frontend(method):
    filename = {"RPP": "v1966_rpp_current_interface", "MPPI": "v2032_mppi_first_common_parallel"}[method]
    frontend = load(EXP / filename / "current_map.py", f"staggered_frontend_{method}")
    frontend.PUBLIC = GRID / "drive/PUBLIC_STATIC_GRID.json"
    return frontend.Frontend(np, public_sha256=frontend.sha(frontend.PUBLIC),
                             parameter_sha256=frontend.sha(frontend.PARAMS))


def rpp(driver, vehicle, task, manifest, folder):
    driver.pilot.BRIDGE = ROOT / "runs/v2286_rpp_plan_retention/libphase_rpp_sync_retained_plan.so"
    solver = driver.build_solver("RPP", task, vehicle, folder, manifest)
    try:
        solver.frontend = staggered_frontend("RPP")
        native_call = solver.lib.phase_rpp_solve
        build_grid = solver.frontend.build
        captured = {}

        def observe_grid(request):
            grid = build_grid(request)
            captured["costmap_sha256"] = hashlib.sha256(np.asarray(grid["cells"], np.uint8).tobytes()).hexdigest()
            captured["measurement_sha256"] = grid["source_receipt_packet_sha256"]
            return grid

        solver.frontend.build = observe_grid

        def observe(*args):
            code = native_call(*args)
            pair = np.ctypeslib.as_array(ctypes.cast(args[-1], ctypes.POINTER(ctypes.c_double)), shape=(2,))
            captured["status"] = code
            captured["command"] = pair.tolist() if code == 0 and np.isfinite(pair).all() else None
            return code

        solver.lib.phase_rpp_solve = observe
        try:
            _, _, receipt = solver.solve(vehicle, task["goal_xy"])
            assert captured["costmap_sha256"] == receipt["costmap_sha256"]
        except RuntimeError as error:
            captured["wrapper_or_native_return"] = str(error)
        return captured
    finally:
        driver.close_solver(solver)


def mppi(driver, view, task, manifest, directory):
    solver = driver.build_solver("MPPI", task, view, directory, manifest)
    try:
        solver.frontend = staggered_frontend("MPPI")
        return solver.call(list(view.body()), view.scan(), task["goal_xy"])
    finally:
        driver.close_solver(solver)


def dwa(driver, view, task, manifest, signed):
    solver = driver.DWA(manifest)
    packet = view.scan()
    state = np.asarray(view.body())
    ranges = np.asarray(packet["ranges"])
    angles = packet["yaw"] + np.arange(len(ranges)) * math.tau / len(ranges)
    points = np.asarray(packet["xy"]) + ranges[:, None] * np.column_stack((np.cos(angles), np.sin(angles)))
    rear = np.asarray(task["leg"])
    centers = rear[:, :2] + .3 * np.column_stack((np.cos(rear[:, 2]), np.sin(rear[:, 2])))
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(centers, axis=0), axis=1))]
    nearest = int(np.argmin(np.linalg.norm(centers[:45] - state[:2], axis=1)))
    target_index = min(len(arc) - 1, int(np.searchsorted(arc, arc[nearest] + .65)))
    target = centers[target_index].tolist()
    config = {**solver.config, "min_speed": -.1} if signed else solver.config
    query, counts, _, namespace, _ = solver.reference.bind(np, manifest, config)
    if signed:
        namespace["_phase_admissible"] = lambda v, w, curvature: abs(v) >= .005 and abs(w) <= abs(v) * curvature + 1e-12
    command, _ = query(state, target, points[ranges < 3. - 1e-8])
    return {"status": 0, "command": list(map(float, command)), "work": counts, "subgoal": target}


def rpccr(driver, view, task, manifest, folder):
    solver = driver.build_solver("RP-CCR", task, view, folder, manifest)
    try:
        speed, yaw, receipt = solver.solve(view, task["goal_xy"])
        return {"status": 0, "command": [speed, yaw], "native_receipt": receipt}
    finally:
        driver.close_solver(solver)


def terminal_screen(runner, driver, native, modules, manifest, vehicle, setup, task, label, expected_gear):
    import policy

    _, _, fixed, _ = modules
    folder = OUT / "solvers" / label
    folder.mkdir(parents=True)
    (folder / "SETUP.json").write_text(json.dumps(setup) + "\n")
    view = native.ControllerView(vehicle, vehicle.scan(), folder)
    rows = {}
    for method, work in (
        ("RP-CCR", lambda: rpccr(driver, view, task, manifest, folder)),
        ("RPP", lambda: rpp(driver, view, task, manifest, folder)),
        ("DWA", lambda: dwa(driver, view, task, manifest, False)),
        ("DWA-signed-sampler", lambda: dwa(driver, view, task, manifest, True)),
        ("MPPI", lambda: [mppi(driver, view, task, manifest, folder) for _ in range(4)]),
    ):
        try:
            outcome = work()
        except Exception as error:
            outcome = {"error_type": type(error).__name__, "detail": str(error), "command": None}
        rows[method] = outcome if isinstance(outcome, list) else [outcome]

    public = runner.worker.public_setup(setup)
    field = policy.Gate(public).footprint
    root = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
    initial = fixed.rpccr_pose.initial(root)
    initial["state"][4] = root["lateral_m_s"]
    stop = np.zeros((runner.STOP, 2))
    for outcomes in rows.values():
        for row in outcomes:
            pair = row.get("command")
            if pair is None or not all(math.isfinite(value) for value in pair):
                row["signed_gate"] = "no_finite_native_return"
                continue
            speed, yaw = pair
            domain = abs(speed) <= .10000001 and abs(yaw) <= abs(speed) / 1.32 + 1e-8
            row["signed_gate"] = "in_domain" if domain else "outside_domain"
            row["expected_gear_match"] = expected_gear * speed >= .005
            if not domain:
                continue
            gear = 1 if speed >= 0. else -1
            row["motion_and_stop"] = {}
            for duration in (5, 320):
                predictor = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
                requests = np.vstack((np.broadcast_to(pair, (duration, 2)), stop))
                proof, _ = runner.certify(predictor, requests, gear, field, policy, public)
                row["motion_and_stop"][str(duration)] = proof
    return {"native_tick": vehicle.count, "expected_gear": expected_gear,
            "common_body": list(view.body()), "row_count": sum(map(len, rows.values())), "returns": rows}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, sha in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        original = EXP / "v2637_staggered_signed_reference_physical"
        current = sys.modules["dispatch"]
        try:
            sys.modules["dispatch"] = load(original / "dispatch.py")
            runner = load(original / "run.py", "v2644_native_reference")
        finally:
            sys.modules["dispatch"] = current
        modules = runner.committed.reference.modules()
        driver, dense, _, _ = modules
        sys.path.insert(0, str(driver.OLD))
        native_path = EXP / "v2469_dynamic_native_proposal_binding"
        try:
            sys.modules["dispatch"] = load(native_path / "dispatch.py")
            native = load(native_path / "run.py", "v2644_native_view")
        finally:
            sys.modules["dispatch"] = current
        folder = REFERENCE / "vehicle"
        setup = runner.read(folder / "SETUP.json")
        task = runner.read(runner.NATIVE / "staggered_partition/TASK.json")
        vehicle, _, _, _, commands, _ = runner.worker.prefix.recorded_vehicle(folder, setup, dense)
        signed = np.asarray(task["signed_path"])
        reverse_start = int(np.flatnonzero(signed[:, 3] == -1)[0]) - 1
        forward_return = reverse_start + int(np.flatnonzero(signed[reverse_start + 1:, 3] == 1)[0])
        assert 0 < reverse_start < forward_return
        study = ((0, 0, reverse_start, "initial", 1), (3410, reverse_start, forward_return, "reverse_entry", -1))
        results = {}
        for tick, start, end, label, gear in study:
            while vehicle.count < tick:
                row = commands[vehicle.count]
                vehicle.step(row[1], row[2], row[5])
            assert vehicle.maximum_ctrl_error == 0.
            route = {**task, "path": signed[start:, :3].tolist(), "leg": signed[start:end + 1, :3].tolist()}
            results[label] = terminal_screen(runner, driver, native, modules, manifest, vehicle, setup, route, label, gear)
        expected_grid = base.read(GRID / "drive/RESULT.json")["first_frame_frontends"]
        for method in ("RPP", "MPPI"):
            for row in results["initial"]["returns"][method]:
                if "costmap_sha256" in row:
                    assert row["costmap_sha256"] == expected_grid[method]["new_costmap_sha256"]
        drive = OUT / "drive"
        drive.mkdir()
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "completed": True, "roots": results, "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
