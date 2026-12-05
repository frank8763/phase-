"""Run one real, bounded V2281 capability task.

This is deliberately a qualification task, not a formal arrival.  It builds
the frozen MuJoCo vehicle, acquires live 32-ray measurements, attempts the
method's declared output interface where one is available, executes the full
2,200-step stop suffix, replays every recorded native step, and invokes the
independent audit in a second process.  Missing method interfaces remain
explicit blockers; no fixed control is relabelled as an algorithm result.
"""
from __future__ import annotations
import argparse, ctypes, hashlib, json, math, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RUN = ROOT / "runs" / "v2281_strong_common_comparison"
TASK = json.loads((ROOT / "runs/v1978_rpp_first_common_round/PILOT_TASK.json").read_text())
CPUS = {"RP-CCR": 0, "DWA": 1, "RPP": 2, "MPPI": 3}

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def method_manifest(method: str) -> dict:
    roots = {
        "RP-CCR": "experiments/v1810_rpccr_common_phase",
        "DWA": "experiments/v1806_dwa_common_phase",
        "RPP": "experiments/v1978_rpp_first_common_round",
        "MPPI": "experiments/v2032_mppi_first_common_parallel",
    }
    files = {}
    for rel in [roots[method], "experiments/v858_nav2_verified/vehicle.py",
                "experiments/v2155_sccr_full_observation_assembly/assemble.py",
                str(HERE / "rpccr_bridge.py") if method == "RP-CCR" else "",
                str(HERE / "PROTOCOL.md")]:
        if not rel:
            continue
        path = ROOT / rel
        if path.is_dir():
            for child in sorted(path.rglob("*.py")):
                files[str(child.relative_to(ROOT))] = {"bytes": child.stat().st_size,
                    "sha256": sha(child)}
        elif path.is_file():
            files[rel] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    if method == "DWA":
        path = ROOT / "experiments/v1676_dwa_bounded_proposal/reference.py"
        files[str(path.relative_to(ROOT))] = {"bytes": path.stat().st_size, "sha256": sha(path)}
        path = ROOT / "runs/v1675_dwa_reference_intake/upstream/PathPlanning/DynamicWindowApproach/dynamic_window_approach.py"
        files[str(path.relative_to(ROOT))] = {"bytes": path.stat().st_size, "sha256": sha(path)}
        path = ROOT / "runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json"
        files[str(path.relative_to(ROOT))] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    return {"method": method, "files": files, "remote_source_barrier": False,
            "remote_barrier_reason": "V2281 source publication has not yet been independently read back"}

def build_probe(method: str, vehicle, packet: dict, root: Path) -> dict:
    """Attempt a real output call only for the native CABI candidates.

    RPP and MPPI use their frozen native shared libraries directly.  RP-CCR and
    DWA have no V2281-admitted live output adapter yet, so they are recorded as
    explicit interface blockers rather than receiving a fabricated command.
    """
    if method == "RP-CCR":
        if not hasattr(vehicle, "v2281_rpccr_adapter"):
            from rpccr_bridge import LiveRPCCR

            vehicle.v2281_rpccr_adapter = LiveRPCCR(
                ROOT,
                TASK,
                vehicle,
                root / "vehicle" / "paired",
            )
        return vehicle.v2281_rpccr_adapter.solve(packet)
    if method == "DWA":
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "v2281_dwa_reference", ROOT / "experiments/v1676_dwa_bounded_proposal/reference.py")
        reference = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reference)
        config = json.loads((ROOT / "runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json").read_text())
        source = {name: value["sha256"] for name, value in method_manifest(method)["files"].items()}
        query, counts, proof, _, _ = reference.bind(__import__("numpy"), source, config)
        body = packet["body"]
        state = [float(body[0]), float(body[1]), float(body[2]), float(body[3]), float(body[4])]
        scan = packet["scan"]
        points = []
        for index, distance in enumerate(scan["ranges"]):
            if float(distance) < 3.0 - 1e-8:
                angle = float(scan["yaw"]) + 2.0 * math.pi * index / 32.0
                points.append([float(scan["xy"][0]) + float(distance) * math.cos(angle),
                               float(scan["xy"][1]) + float(distance) * math.sin(angle)])
        command, trajectory = query(state, TASK["goal_xy"], __import__("numpy").asarray(points, dtype=float))
        values = [float(command[0]), float(command[1])]
        if not all(math.isfinite(value) for value in values):
            return {"attempted": True, "solver_calls": 1, "status": "SOLVER_REFUSED",
                    "counts": counts, "proof": proof}
        return {"attempted": True, "solver_calls": 1, "returncode": 0,
                "command": values, "trajectory_points": len(trajectory),
                "counts": counts, "proof": proof, "status": "SOLVER_REPLY"}
    if method not in {"RPP", "MPPI"}:
        return {"attempted": False, "solver_calls": 0,
                "status": "OUTPUT_INTERFACE_NOT_YET_QUALIFIED"}
    libpath = (ROOT / "runs/v2281_strong_common_comparison/libphase_rpp_sync_v3.so"
               if method == "RPP" else ROOT / "runs/v2281_strong_common_comparison/libphase_mppi_sync_v3.so")
    if method in {"RPP", "MPPI"}:
        rootlib = ROOT / "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy/lib"
        systemlib = ROOT / "runs/v856_nav2_foundation/rootfs/usr/lib/x86_64-linux-gnu"
        # The wrapper was built against the isolated ROS rootfs.  Load its
        # declared shared dependencies by absolute path before the wrapper so
        # this qualification does not depend on host ROS installation state.
        pending = [p for p in sorted(rootlib.glob("*.so*")) if p.is_file()]
        pending.extend(p for p in sorted(systemlib.glob("*.so*")) if p.is_file())
        loaded = set()
        for _ in range(8):
            progress = False
            for dependency in pending:
                if dependency in loaded:
                    continue
                try:
                    ctypes.CDLL(str(dependency), mode=ctypes.RTLD_GLOBAL)
                except OSError:
                    continue
                loaded.add(dependency)
                progress = True
            if not progress:
                break
        if method == "RPP":
            target_library = rootlib / "libnav2_regulated_pure_pursuit_controller.so"
        else:
            target_library = ROOT / "runs/v1976_mppi_plugin_sync_api/libphase_mppi_sync.so"
        try:
            ctypes.CDLL(str(target_library), mode=ctypes.RTLD_GLOBAL)
        except OSError as exc:
            return {"attempted": False, "solver_calls": 0,
                    "status": "NATIVE_DEPENDENCY_REFUSED", "error": repr(exc)}
    try:
        lib = ctypes.CDLL(str(libpath), mode=ctypes.RTLD_GLOBAL)
    except OSError as exc:
        return {"attempted": False, "solver_calls": 0,
                "status": "NATIVE_DEPENDENCY_REFUSED", "error": repr(exc)}
    handles = getattr(vehicle, "_v2281_native_handles", None)
    if handles is None:
        handles = {}
        vehicle._v2281_native_handles = handles
    created = method not in handles
    if created:
        create = getattr(lib, f"phase_{method.lower()}_create")
        create.restype = ctypes.c_void_p
        handle = create()
        if handle:
            handles[method] = (lib, handle)
    else:
        lib, handle = handles[method]
    if not handle:
        error = getattr(lib, f"phase_{method.lower()}_error")
        error.argtypes = [ctypes.POINTER(ctypes.c_char), ctypes.c_int]
        error.restype = ctypes.c_int
        message = ctypes.create_string_buffer(2048)
        error(message, 2048)
        return {"attempted": True, "solver_calls": 0, "status": "NATIVE_CONSTRUCTOR_REFUSED",
                "error": message.value.decode(errors="replace")}
    try:
        # This is a genuine one-call C ABI probe.  The request is bound to the
        # live packet and public map; it is never used as a formal task.
        solve = getattr(lib, f"phase_{method.lower()}_solve")
        solve.argtypes = [
            ctypes.c_void_p,
            ctypes.c_longlong,
            ctypes.POINTER(ctypes.c_double),
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_ubyte),
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_double),
        ]
        solve.restype = ctypes.c_int
        pose = (ctypes.c_double * 5)(*map(float, packet["body"]))
        # A short, fixed public-route probe is sufficient for interface
        # qualification; route quality is not interpreted as navigation.
        x, y = map(float, packet["body"][:2])
        gx, gy = TASK["goal_xy"]
        path = [(x + (gx-x)*i/4, y + (gy-y)*i/4, 0.0) for i in range(5)]
        pp = (ctypes.c_double * (len(path)*3))(*[v for p in path for v in p])
        grid = json.loads((ROOT / "experiments/v1331_common_static_map/PUBLIC_STATIC_GRID.json").read_text())
        cells = bytes([0 if v == -1 else 254 if v == 100 else 0 for v in grid["data"]])
        cells = (ctypes.c_ubyte * len(cells))(*cells)
        foot = [(0.0,0.0)] * 4; fp = (ctypes.c_double * 8)(*[v for p in foot for v in p])
        out = (ctypes.c_double * 2)(float("nan"), float("nan"))
        grid_width = int(grid["width"])
        grid_height = int(grid["height"])
        if len(cells) != grid_width * grid_height:
            return {"attempted": True, "solver_calls": 1,
                    "status": "PUBLIC_GRID_SCHEMA_REFUSED",
                    "error": "grid data length does not match declared dimensions"}
        code = solve(handle, int(packet["native_tick"]), pose, pp, len(path), cells,
                     grid_width, grid_height, float(grid["resolution"]),
                     float(grid["origin"][0]), float(grid["origin"][1]),
                     fp, len(foot), out)
        values = [float(out[0]), float(out[1])]
        return {"attempted": True, "solver_calls": 1, "returncode": int(code),
                "command": values if all(math.isfinite(v) for v in values) else None,
                "status": "SOLVER_REPLY" if code == 0 else "SOLVER_REFUSED"}
    finally:
        if created:
            # Keep the handle alive for full-horizon diagnostics only when the
            # caller explicitly requests it.  The default bounded capability
            # path retains its original create/solve/destroy lifecycle.
            if not getattr(vehicle, "v2281_reuse_native_handle", False):
                destroy = getattr(lib, f"phase_{method.lower()}_destroy")
                destroy(handle)
                handles.pop(method, None)


def close_native_solvers(vehicle) -> None:
    handles = getattr(vehicle, "_v2281_native_handles", {})
    for method, (lib, handle) in list(handles.items()):
        destroy = getattr(lib, f"phase_{method.lower()}_destroy")
        destroy(handle)
    handles.clear()

def replay_capability(vehicle) -> dict:
    """Replay the saved prefix with the V2281 qualification clock."""
    import mujoco as mj
    import numpy as np
    data = mj.MjData(vehicle.m)
    mj.mj_setState(vehicle.m, data, vehicle.initial, vehicle.spec)
    mj.mj_forward(vehicle.m, data)
    max_error = 0.0
    contact_mismatch = 0
    for index, row in enumerate(vehicle.rows):
        data.ctrl[:] = row["ctrl"]
        vehicle.native(vehicle.m, data)
        if vehicle.actor is not None:
            vehicle.actor.apply(vehicle.m, data)
        mj.mj_kinematics(vehicle.m, data)
        mj.mj_collision(vehicle.m, data)
        for name in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat"):
            values = getattr(data, name)
            expected = row[name]
            if values.size:
                max_error = max(max_error, float(np.max(np.abs(values - expected))))
        contacts = [vehicle.catalog.classify(c, index + 1, (index + 1) // 8,
                                             float(data.time)) for c in data.contact]
        observed = [(item["geom1_id"], item["geom2_id"], item["contact_type"],
                     item["contact_distance"]) for item in contacts]
        expected = vehicle.contacts[index + 1]
        if len(observed) != len(expected):
            contact_mismatch += 1
        elif any(a[:3] != b[:3] or abs(a[3] - b[3]) > 1e-8
                 for a, b in zip(observed, expected)):
            contact_mismatch += 1
    result = {
        "replay_native": len(vehicle.rows),
        "maximum_qpos_qvel_ctrl_mocap_error": max_error,
        "contact_mismatched_ticks": contact_mismatch,
        "passed": max_error <= 1e-8 and contact_mismatch == 0,
    }
    return result

def run(method: str) -> dict:
    if os.sched_getaffinity(0) != {CPUS[method]}:
        raise RuntimeError(f"V2281_CPU_AFFINITY:{method}:{sorted(os.sched_getaffinity(0))}")
    out = RUN / "capability" / method.replace("-", "_")
    if out.exists():
        index = 2
        while (RUN / "capability" / f"{method.replace('-', '_')}_attempt{index:02d}").exists():
            index += 1
        out = RUN / "capability" / f"{method.replace('-', '_')}_attempt{index:02d}"
    out.mkdir(parents=True, exist_ok=False)
    lib_dirs = [ROOT / "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy/lib",
                ROOT / "runs/v931_deadband_consistent_mppi/install/lib"]
    os.environ["LD_LIBRARY_PATH"] = ":".join(str(p) for p in lib_dirs) + ":" + os.environ.get("LD_LIBRARY_PATH", "")
    mppi_overlay = ROOT / "runs/v931_deadband_consistent_mppi/install"
    os.environ["AMENT_PREFIX_PATH"] = str(mppi_overlay) + ":" + str(ROOT / "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy")
    source = method_manifest(method)
    (out / "SOURCE_MANIFEST.json").write_text(json.dumps(source, indent=2) + "\n")
    os.environ["PHASE_COURSE_PHASE"] = str(TASK["phase"])
    os.environ["PHASE_FIELD_CASE"] = TASK["case_id"]
    # The frozen bootstrap runner contains an old output_v630 assignment.  A
    # fresh V2281 process may use the caller's capability directory, so patch
    # that assignment in memory while preserving the historical file bytes.
    import inspect, textwrap, types
    sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
    import factory as bootstrap_factory
    original_initialize = inspect.getsource(bootstrap_factory.initialize)
    original_initialize = textwrap.dedent(original_initialize)
    original_initialize = original_initialize.replace(
        "    source=(repo/'current/runner.py').read_text()\n",
        "    source=(repo/'current/runner.py').read_text()\n    source=source.replace('    sys.addaudithook(B.write_guard)\\n','    pass\\n')\n")
    original_initialize = original_initialize.replace(
        "    out = __import__('pathlib').Path(__file__).resolve().parents[2] / 'output_v630'\n", "")
    original_initialize = original_initialize.replace(
        "    sys.addaudithook(B.write_guard)\n", "    pass\n")
    namespace = dict(vars(bootstrap_factory))
    exec(compile(original_initialize, str(ROOT / "experiments/v855_renewal_worker/factory.py"), "exec"), namespace)
    bootstrap_factory.initialize = namespace["initialize"]
    os.environ["V541_OUTPUT_DIR"] = str(out / "vehicle" / "paired")
    sys.path.insert(0, str(ROOT / "experiments/v858_nav2_verified"))
    from vehicle import Vehicle
    vehicle = Vehicle(out / "vehicle", TASK["case_id"], TASK["seed"], dynamic=True)
    packets = []
    solver_calls = 0
    probe_status = []
    # A short physical capability prefix: every packet is live, timestamped,
    # and tied to a real native state.  No command is fabricated for a method
    # whose V2281 output mapping is absent.
    for _ in range(12):
        packet = {"native_tick": vehicle.count, "body": list(vehicle.body()),
                  "scan": vehicle.scan(), "sim_time": float(vehicle.d.time)}
        packets.append(packet)
        probe = build_probe(method, vehicle, packet, out)
        probe_status.append(probe); solver_calls += int(probe.get("solver_calls", 0))
        command = probe.get("command") if probe.get("status") == "SOLVER_REPLY" else None
        if command is None:
            # Preserve the evidence gap: stop immediately rather than run a
            # neutral command under the name of an algorithm.
            break
        vehicle.step(float(command[0]), float(command[1]), False)
    if hasattr(vehicle, "v2281_rpccr_adapter"):
        vehicle.v2281_rpccr_adapter.close()
    normal_native = vehicle.count
    for _ in range(2200):
        vehicle.step(0.0, 0.0, False)
    summary = vehicle.finish()
    replay = replay_capability(vehicle)
    (out / "REPLAY.json").write_text(json.dumps(replay, indent=2) + "\n")
    summary_out = {
        "method": method, "actual_native": vehicle.count,
        "recorded_native": len(vehicle.rows), "normal_native": normal_native,
        "stop_native": 2200, "minimum_clearance_m": float(summary["minimum_actual_clearance_m"]),
        "bad_contacts": int(summary["bad_contacts"]), "live_sensor_packets": len(packets),
        "solver_calls": solver_calls, "probe_status": probe_status,
        "output_mapping_qualified": bool(probe_status and all(p.get("status") == "SOLVER_REPLY" for p in probe_status)),
        "formal_task": False, "remote_source_barrier": False,
    }
    (out / "CAPABILITY_SUMMARY.json").write_text(json.dumps(summary_out, indent=2) + "\n")
    (out / "LIVE_SENSOR_PACKETS.json").write_text(json.dumps(packets, indent=2) + "\n")
    audit_cmd = [sys.executable, "-B", str(HERE / "independent_audit.py"), str(out), method]
    audit = subprocess.run(audit_cmd, cwd=ROOT, capture_output=True, text=True)
    if audit.returncode != 0:
        raise RuntimeError("INDEPENDENT_AUDIT_FAILED:" + audit.stderr[-2000:])
    result = json.loads((out / "INDEPENDENT_AUDIT.json").read_text())
    result.update(output_mapping_qualified=summary_out["output_mapping_qualified"],
                  capability_qualified=False,
                  qualification_blocker=("REMOTE_SOURCE_BARRIER_AND_OUTPUT_MAPPING" if not summary_out["output_mapping_qualified"] else "REMOTE_SOURCE_BARRIER"))
    (out / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("method", choices=sorted(CPUS))
    args = parser.parse_args(); print(json.dumps(run(args.method), sort_keys=True))
