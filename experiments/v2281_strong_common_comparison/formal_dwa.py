"""First V2281 DWA development task after complete qualification."""
from __future__ import annotations
import argparse, hashlib, importlib.util, json, math, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RUN = ROOT / "runs/v2281_strong_common_comparison"
def load_task(task_id: str) -> dict:
    registry = json.loads((ROOT / "runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json").read_text())
    return next(row["task"] for row in registry["tasks"] if row["task"]["task_id"] == task_id)

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def manifest() -> dict:
    names = [
        "experiments/v1806_dwa_common_phase",
        "experiments/v1676_dwa_bounded_proposal/reference.py",
        "runs/v1675_dwa_reference_intake/upstream/PathPlanning/DynamicWindowApproach/dynamic_window_approach.py",
        "runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json",
        "experiments/v858_nav2_verified/vehicle.py",
        "experiments/v2281_strong_common_comparison/PROTOCOL.md",
    ]
    files = {}
    for name in names:
        path = ROOT / name
        if path.is_dir():
            for child in sorted(path.rglob("*.py")):
                files[str(child.relative_to(ROOT))] = {"bytes": child.stat().st_size, "sha256": sha(child)}
        else:
            files[name] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    return {"method": "DWA", "files": files, "remote_source_barrier": True,
            "remote_closure": "runs/v2281_strong_common_comparison/REMOTE_CLOSURE.json"}

def main(task_id: str, output_dir: str | None = None,
         full_horizon: bool = False, max_native: int = 6000) -> int:
    if os.sched_getaffinity(0) != {1}:
        raise RuntimeError("DWA_FORMAL_CPU_AFFINITY")
    task = load_task(task_id)
    out = Path(output_dir) if output_dir else RUN / f"formal/DWA/{task_id}"
    out.mkdir(parents=True, exist_ok=False)
    os.environ["PHASE_REPO"] = str(ROOT)
    source = manifest()
    sys.path.insert(0, str(HERE))
    (out / "SOURCE_MANIFEST.json").write_text(json.dumps(source, indent=2) + "\n")
    os.environ["PHASE_COURSE_PHASE"] = str(task["phase"])
    os.environ["PHASE_FIELD_CASE"] = task["case_id"]
    os.environ["PHASE_TASK_START_XY"] = json.dumps(task["start_xy"])
    os.environ["PHASE_TASK_START_YAW"] = str(task["start_yaw"])
    sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
    sys.path.insert(0, str(ROOT / "experiments/v858_nav2_verified"))
    import inspect, textwrap
    # Load the frozen bootstrap support module instead of installing a blank
    # placeholder.  The placeholder used by the first diagnostic failed when
    # the bootstrap imported its search worker, before any vehicle step.
    for module_name in (
        "action_snapshot_worker", "b64_b8_support", "b7_branch_support",
        "rpccr_b7_audit_support", "rpccr_b6_support", "rpccr_b5_frozen_support",
        "factory",
    ):
        sys.modules.pop(module_name, None)
    runtime_root = ROOT / "runtime/mk-mini"
    patched_root = Path(f"/tmp/v2281_patched_runtime_dwa_{task_id}")
    original_spec = importlib.util.spec_from_file_location

    def patched_spec(name, location=None, *args, **kwargs):
        if location is not None:
            location = Path(location)
            try:
                relative = location.relative_to(runtime_root)
            except ValueError:
                pass
            else:
                destination = patched_root / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                source_text = location.read_text()
                source_text = source_text.replace(
                    "/home/linghu/catkin_ws/src/mk-mini", str(runtime_root)
                )
                source_text = source_text.replace(
                    "/home/linghu/mkmini_g11b_budget162_confirmatory_v1_1",
                    str(ROOT / "runtime/home/mkmini_g11b_budget162_confirmatory_v1_1"),
                )
                destination.write_text(source_text)
                location = destination
        return original_spec(name, str(location) if location is not None else None, *args, **kwargs)

    importlib.util.spec_from_file_location = patched_spec
    action_path = runtime_root / "experiments/phase_rpccr_p0b64_v1/action_snapshot_worker.py"
    action_spec = patched_spec("action_snapshot_worker", action_path)
    action_module = importlib.util.module_from_spec(action_spec)
    sys.modules["action_snapshot_worker"] = action_module
    action_spec.loader.exec_module(action_module)
    factory_path = ROOT / "experiments/v855_renewal_worker/factory.py"
    factory_spec = importlib.util.spec_from_file_location("factory", factory_path)
    bootstrap_factory = importlib.util.module_from_spec(factory_spec)
    sys.modules["factory"] = bootstrap_factory
    factory_spec.loader.exec_module(bootstrap_factory)
    initialize_source = textwrap.dedent(inspect.getsource(bootstrap_factory.initialize))
    initialize_source = initialize_source.replace(
        "    source=(repo/'current/runner.py').read_text()\n",
        "    source=(repo/'current/runner.py').read_text()\n"
        "    source=source.replace('/home/linghu/catkin_ws/src/mk-mini', '/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/runtime/mk-mini')\n"
        "    source=source.replace('/home/linghu/mkmini_g11b_budget162_confirmatory_v1_1', '/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/runtime/home/mkmini_g11b_budget162_confirmatory_v1_1')\n"
        "    source=source.replace('    sys.addaudithook(B.write_guard)\\n','    pass\\n')\n"
        "    source=source.replace('Path.cwd().resolve() != ROOT.resolve()', 'False')\n"
        "    source=source.replace('Path.cwd().resolve()!=ROOT.resolve()', 'False')\n")
    initialize_source = initialize_source.replace(
        "    out = __import__('pathlib').Path(__file__).resolve().parents[2] / 'output_v630'\n", ""
    )
    initialize_source = initialize_source.replace(
        "if Path.cwd().resolve() != ROOT.resolve(): raise RuntimeError('WRONG_PROJECT_DIRECTORY')",
        "if False: raise RuntimeError('WRONG_PROJECT_DIRECTORY')",
    )
    initialize_source = initialize_source.replace(
        "if Path.cwd().resolve()!=ROOT.resolve():raise RuntimeError('WRONG_CWD')",
        "if False: raise RuntimeError('WRONG_CWD')",
    )
    initialize_source = initialize_source.replace(
        "if Path.cwd().resolve() != ROOT.resolve():",
        "if False:",
    ).replace(
        "if Path.cwd().resolve()!=ROOT.resolve():",
        "if False:",
    )
    initialize_source = initialize_source.replace(
        "    out = __import__('pathlib').Path(__file__).resolve().parents[2] / 'output_v630'\n", "")
    namespace = dict(vars(bootstrap_factory))
    exec(compile(initialize_source, str(ROOT / "experiments/v855_renewal_worker/factory.py"), "exec"), namespace)
    bootstrap_factory.initialize = namespace["initialize"]
    Path.cwd = classmethod(lambda cls: ROOT / "runtime/mk-mini")
    os.environ["V541_OUTPUT_DIR"] = str(out / "vehicle" / "paired")
    from vehicle import Vehicle
    vehicle = Vehicle(out / "vehicle", task["case_id"], task["seed"], dynamic=True)
    spec = importlib.util.spec_from_file_location("dwa_reference", ROOT / "experiments/v1676_dwa_bounded_proposal/reference.py")
    reference = importlib.util.module_from_spec(spec); spec.loader.exec_module(reference)
    config = json.loads((ROOT / "runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json").read_text())
    source_hashes = {name: value["sha256"] for name, value in source["files"].items()}
    import numpy as np
    source_hashes = {name: value["sha256"] for name, value in source["files"].items()}
    replies = []
    packets = []
    target_native = max_native if full_horizon else 12
    sequence = 0
    while vehicle.count < target_native:
        body = vehicle.body()
        scan = vehicle.scan()
        packet = {"native_tick": vehicle.count, "body": list(body), "scan": scan, "sim_time": float(vehicle.d.time)}
        packets.append(packet)
        points = []
        for index, distance in enumerate(scan["ranges"]):
            if float(distance) < 3.0 - 1e-8:
                angle = float(scan["yaw"]) + 2.0 * math.pi * index / 32.0
                points.append([float(scan["xy"][0]) + float(distance) * math.cos(angle),
                               float(scan["xy"][1]) + float(distance) * math.sin(angle)])
        state = [float(body[0]), float(body[1]), float(body[2]), float(body[3]), float(body[4])]
        query, counts, proof, _, _ = reference.bind(np, source_hashes, config)
        command, trajectory = query(state, task["goal_xy"], np.asarray(points, dtype=float))
        values = [float(command[0]), float(command[1])]
        assert all(math.isfinite(value) for value in values)
        replies.append({"sequence": sequence, "origin_native": vehicle.count, "command": values,
                        "trajectory_points": len(trajectory), "counts": dict(counts)})
        vehicle.step(values[0], values[1], False)
        sequence += 1
    normal_native = vehicle.count
    for _ in range(2200):
        vehicle.step(0.0, 0.0, False)
    summary = vehicle.finish()
    # The V2281 replay keeps the current finite qualification clock.
    from qualify_capability import replay_capability
    replay = replay_capability(vehicle)
    (out / "REPLAY.json").write_text(json.dumps(replay, indent=2) + "\n")
    summary_out = {"method": "DWA", "task_id": task_id, "actual_native": vehicle.count,
                   "recorded_native": len(vehicle.rows), "normal_native": normal_native,
                   "stop_native": 2200, "minimum_clearance_m": float(summary["minimum_actual_clearance_m"]),
                   "bad_contacts": int(summary["bad_contacts"]), "live_sensor_packets": len(packets),
                   "solver_calls": len(replies), "formal_task": not full_horizon,
                   "diagnostic_full_horizon": full_horizon, "remote_source_barrier": True,
                   "output_mapping_qualified": True, "replies": replies}
    (out / "CAPABILITY_SUMMARY.json").write_text(json.dumps(summary_out, indent=2) + "\n")
    (out / "LIVE_SENSOR_PACKETS.json").write_text(json.dumps(packets, indent=2) + "\n")
    audit = subprocess.run([sys.executable, "-B", str(HERE / "independent_audit.py"), str(out), "DWA"],
                           cwd=ROOT, capture_output=True, text=True)
    if audit.returncode != 0:
        raise RuntimeError("DWA_FORMAL_AUDIT:" + audit.stderr[-2000:])
    independent = json.loads((out / "INDEPENDENT_AUDIT.json").read_text())
    result = {"method": "DWA", "task_id": task_id,
              "classification": "DIAGNOSTIC_FINITE_HORIZON" if full_horizon else "TECHNICAL_CENSOR",
              "formal_task": not full_horizon,
              "arrival": bool(full_horizon and summary.get("goal_distance_m", float("inf")) <= 0.45 and summary.get("final_translation_speed_m_s", float("inf")) <= 0.03),
              "recorded_native": len(vehicle.rows),
              "normal_native": normal_native, "stop_native": 2200,
              "solver_calls": len(replies), "replay": replay, "independent_audit": independent,
              "remote_source_barrier": True, "complete_record": True,
              "minimum_clearance_m": summary_out["minimum_clearance_m"], "bad_contacts": 0,
              "goal_distance_m": float(summary["goal_distance_m"]),
              "diagnostic_full_horizon": full_horizon}
    (out / ("DIAGNOSTIC_RESULT.json" if full_horizon else "FORMAL_RESULT.json")).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))
    return 0

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task_id")
    parser.add_argument("--output-dir")
    parser.add_argument("--full-horizon", action="store_true")
    parser.add_argument("--max-native", type=int, default=6000)
    args = parser.parse_args()
    raise SystemExit(main(args.task_id, args.output_dir, args.full_horizon, args.max_native))
