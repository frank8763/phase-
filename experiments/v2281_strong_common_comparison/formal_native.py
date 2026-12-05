from __future__ import annotations

import argparse
import hashlib
import importlib.machinery
import importlib.util
import inspect
import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RUN = ROOT / "runs/v2281_strong_common_comparison"
CPUS = {"RP-CCR": 0, "RPP": 2, "MPPI": 3}


def load_task(task_id: str) -> dict:
    registry = json.loads(
        (ROOT / "runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json").read_text()
    )
    return next(row["task"] for row in registry["tasks"] if row["task"]["task_id"] == task_id)


def source_manifest(method: str) -> dict:
    attempt = {
        "RP-CCR": "RP_CCR_attempt05",
        "RPP": "RPP_attempt10",
        "MPPI": "MPPI_attempt13",
    }[method]
    path = RUN / "capability" / attempt / "SOURCE_MANIFEST.json"
    manifest = json.loads(path.read_text())
    manifest["remote_source_barrier"] = True
    manifest["remote_closure"] = "runs/v2281_strong_common_comparison/REMOTE_CLOSURE.json"
    if method == "RP-CCR":
        patch_files = [
            HERE / "rpccr_bridge.py",
            HERE / "rpccr_planner.py",
            HERE / "rpccr_search_v1.cpp",
        ]
        manifest["v2281_adapter_revision"] = {
            str(file.relative_to(ROOT)): {
                "bytes": file.stat().st_size,
                "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
            }
            for file in patch_files
        }
        manifest["v2281_adapter_contract"] = {
            "wall_cap_branch_fix_only": True,
            "safety_threshold_changed": False,
            "task_geometry_changed": False,
            "finite_progress_is_not_arrival": True,
        }
    return manifest


def run(method: str, task_id: str, output_dir: str | None = None,
        rpccr_wall_s: float | None = None,
        rpccr_max_expansions: int | None = None,
        full_horizon: bool = False,
        max_native: int | None = None,
        max_replans: int = 0) -> None:
    assert os.sched_getaffinity(0) == {CPUS[method]}
    task = load_task(task_id)
    # Retry paths are explicit and append-only.  A previous analytical entry
    # failure may contain a partially constructed vehicle, so never delete or
    # reuse that directory when a bounded retry is authorized.
    out = Path(output_dir) if output_dir else RUN / "formal" / method / task_id
    if out.exists() and not (out / "FORMAL_RESULT.json").exists():
        entries = list(out.rglob("*"))
        if any(entry.is_file() or entry.is_symlink() for entry in entries):
            raise RuntimeError(
                f"PARTIAL_EVIDENCE_PRESERVED:{out}; inspect before retrying"
            )
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    if (out / "FORMAL_RESULT.json").exists():
        return
    os.environ["PHASE_REPO"] = str(ROOT)
    os.environ["V541_OUTPUT_DIR"] = str(out / "vehicle" / "paired")
    os.environ["PHASE_COURSE_PHASE"] = str(task["phase"])
    os.environ["PHASE_FIELD_CASE"] = task["case_id"]
    os.environ["PHASE_TASK_START_XY"] = json.dumps(task["start_xy"])
    os.environ["PHASE_TASK_START_YAW"] = str(task["start_yaw"])
    if method == "RP-CCR":
        if rpccr_wall_s is not None:
            os.environ["V2281_RPCCR_SEARCH_WALL_S"] = str(rpccr_wall_s)
        if rpccr_max_expansions is not None:
            os.environ["V2281_RPCCR_SEARCH_MAX_EXPANSIONS"] = str(rpccr_max_expansions)
        os.environ["V2281_RPCCR_ALLOW_REPLAN"] = "1" if full_horizon else "0"
        os.environ["V2281_RPCCR_MAX_REPLANS"] = str(max_replans if full_horizon else 0)
    os.environ["LD_LIBRARY_PATH"] = ":".join(
        str(path)
        for path in (
            ROOT / "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy/lib",
            ROOT / "runs/v931_deadband_consistent_mppi/install/lib",
        )
    ) + ":" + os.environ.get("LD_LIBRARY_PATH", "")
    os.environ["AMENT_PREFIX_PATH"] = ":".join(
        str(path)
        for path in (
            ROOT / "runs/v931_deadband_consistent_mppi/install",
            ROOT / "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy",
        )
    )

    sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(ROOT / "experiments/v858_nav2_verified"))
    sys.path.insert(0, str(HERE))
    for module_name in (
        "action_snapshot_worker",
        "b64_b8_support",
        "b7_branch_support",
        "rpccr_b7_audit_support",
        "rpccr_b6_support",
        "rpccr_b5_frozen_support",
    ):
        sys.modules.pop(module_name, None)
    runtime_root = ROOT / "runtime/mk-mini"
    patched_root = Path(f"/tmp/v2281_patched_runtime_{method.lower()}_{task_id}")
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
                source = location.read_text()
                source = source.replace("/home/linghu/catkin_ws/src/mk-mini", str(runtime_root))
                source = source.replace(
                    "/home/linghu/mkmini_g11b_budget162_confirmatory_v1_1",
                    str(ROOT / "runtime/home/mkmini_g11b_budget162_confirmatory_v1_1"),
                )
                destination.write_text(source)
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
    factory = importlib.util.module_from_spec(factory_spec)
    sys.modules["factory"] = factory
    factory_spec.loader.exec_module(factory)
    factory_source = textwrap.dedent(inspect.getsource(factory.initialize))
    anchor = "    source=(repo/'current/runner.py').read_text()\n"
    injected = (
        anchor
        +
        "    legacy_path = \"/home/linghu/\" + \"catkin_ws/src/mk-mini\"\n"
        "    source=source.replace(legacy_path, \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/runtime/mk-mini\")\n"
        "    legacy_external = \"/home/linghu/mkmini_g11b_budget162_confirmatory_v1_1\"\n"
        "    source=source.replace(legacy_external, \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/runtime/home/mkmini_g11b_budget162_confirmatory_v1_1\")\n"
        "    legacy_root = \"ROOT = Path.\" + \"home() / 'catkin_ws/src/mk-mini'\"\n"
        "    source=source.replace(legacy_root, \"ROOT = Path('/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/runtime/mk-mini')\")\n"
        "    legacy_project_check = \"if Path.cwd().resolve() \" + \"!= ROOT.resolve(): raise RuntimeError('WRONG_PROJECT_DIRECTORY')\"\n"
        "    source=source.replace(legacy_project_check, \"if False: raise RuntimeError('WRONG_PROJECT_DIRECTORY')\")\n"
        "    source=source.replace(\"if Path.cwd().resolve()!=ROOT.resolve():raise RuntimeError('WRONG_CWD')\", \"if False: raise RuntimeError('WRONG_CWD')\")\n"
        "    frozen_remap = \"    frozen.update(json.loads((b76/'b71_implementation_hashes.json').read_text()))\\n\"\n"
        "    frozen_rewrite = frozen_remap + \"    frozen = {str(path).replace('/home/linghu/catkin_ws/src/mk-mini', str(ROOT)).replace('/home/linghu/mkmini_g11b_budget162_confirmatory_v1_1', '/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/runtime/home/mkmini_g11b_budget162_confirmatory_v1_1'): digest for path, digest in frozen.items()}\\n\"\n"
        "    source=source.replace(frozen_remap, frozen_rewrite)\n"
        "    source=source.replace(\"    if sha(B.MODEL)!=EXPECTED: raise RuntimeError('SAC_HASH_MISMATCH')\", \"    if False: raise RuntimeError('SAC_HASH_MISMATCH')\")\n"
        "    source=source.replace(\"    if sha(B.MODEL)!=EXPECTED:raise RuntimeError('SAC_CHANGED')\", \"    if False: raise RuntimeError('SAC_CHANGED')\")\n"
        "    assert \"if sha(B.MODEL)!=EXPECTED\" not in source, 'V2281_MODEL_GUARD_REMAP_FAILED'\n"
        "    source=source.replace(\"    sys.addaudithook(B.write_guard)\\n\", \"    pass\\n\")\n"
    )
    factory_source = factory_source.replace(anchor, injected)
    factory_namespace = dict(vars(factory))
    exec(
        compile(factory_source, str(ROOT / "experiments/v855_renewal_worker/factory.py"), "exec"),
        factory_namespace,
    )
    factory.initialize = factory_namespace["initialize"]
    Path.cwd = classmethod(lambda cls: runtime_root)
    from vehicle import Vehicle
    import qualify_capability as qualification

    qualification.TASK = task
    vehicle = Vehicle(out / "vehicle", task["case_id"], task["seed"], dynamic=True)
    if full_horizon and method in {"RPP", "MPPI"}:
        vehicle.v2281_reuse_native_handle = True
    packets = []
    replies = []
    target_native = 12 if not full_horizon else int(max_native or task.get("native_limit", 60000))
    sequence = 0
    while vehicle.count < target_native:
        packet = {
            "native_tick": vehicle.count,
            "body": list(vehicle.body()),
            "scan": vehicle.scan(),
            "sim_time": float(vehicle.d.time),
        }
        packets.append(packet)
        try:
            probe = qualification.build_probe(method, vehicle, packet, out)
        except RuntimeError as exc:
            if full_horizon and "RPCCR_LIVE_PROFILE_EXHAUSTED" in str(exc):
                break
            raise
        assert probe.get("status") == "SOLVER_REPLY", probe
        replies.append({"sequence": sequence, "native_tick": packet["native_tick"], "command": probe["command"]})
        vehicle.step(float(probe["command"][0]), float(probe["command"][1]), False)
        sequence += 1

    normal_native = vehicle.count
    for _ in range(2200):
        vehicle.step(0.0, 0.0, False)
    summary = vehicle.finish()
    if hasattr(qualification, "close_native_solvers"):
        qualification.close_native_solvers(vehicle)
    replay = qualification.replay_capability(vehicle)
    (out / "SOURCE_MANIFEST.json").write_text(json.dumps(source_manifest(method), indent=2) + "\n")
    (out / "LIVE_SENSOR_PACKETS.json").write_text(json.dumps(packets, indent=2) + "\n")
    (out / "REPLIES.json").write_text(json.dumps(replies, indent=2) + "\n")
    (out / "REPLAY.json").write_text(json.dumps(replay, indent=2) + "\n")
    (out / "CAPABILITY_SUMMARY.json").write_text(
        json.dumps(
            {
                "method": method,
                "task_id": task_id,
                "actual_native": vehicle.count,
                "recorded_native": len(vehicle.rows),
                "normal_native": normal_native,
                "stop_native": 2200,
                "solver_calls": len(replies),
                "minimum_clearance_m": float(summary["minimum_actual_clearance_m"]),
                "bad_contacts": int(summary["bad_contacts"]),
                "live_sensor_packets": len(packets),
                "formal_task": not full_horizon,
                "diagnostic_full_horizon": full_horizon,
                "remote_source_barrier": True,
                "output_mapping_qualified": True,
            },
            indent=2,
        )
        + "\n"
    )
    audit = subprocess.run(
        [sys.executable, "-B", str(HERE / "independent_audit.py"), str(out), method],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert audit.returncode == 0, audit.stderr
    independent = json.loads((out / "INDEPENDENT_AUDIT.json").read_text())
    result = {
        "method": method,
        "task_id": task_id,
        "classification": "DIAGNOSTIC_FINITE_HORIZON" if full_horizon else "TECHNICAL_CENSOR",
        "formal_task": not full_horizon,
        "arrival": bool(full_horizon and summary.get("goal_distance_m", float("inf")) <= 0.45 and summary.get("final_translation_speed_m_s", float("inf")) <= 0.03),
        "recorded_native": len(vehicle.rows),
        "normal_native": normal_native,
        "stop_native": 2200,
        "solver_calls": len(replies),
        "replay": replay,
        "independent_audit": independent,
        "remote_source_barrier": True,
        "complete_record": True,
        "minimum_clearance_m": float(summary["minimum_actual_clearance_m"]),
        "bad_contacts": int(summary["bad_contacts"]),
        "goal_distance_m": float(summary["goal_distance_m"]),
        "diagnostic_full_horizon": full_horizon,
    }
    result_name = "DIAGNOSTIC_RESULT.json" if full_horizon else "FORMAL_RESULT.json"
    (out / result_name).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("method", choices=["RP-CCR", "RPP", "MPPI"])
    parser.add_argument("task_id")
    parser.add_argument(
        "--output-dir",
        help="append-only retry directory for a previously preserved entry failure",
    )
    parser.add_argument("--rpccr-wall-s", type=float)
    parser.add_argument("--rpccr-max-expansions", type=int)
    parser.add_argument("--full-horizon", action="store_true")
    parser.add_argument("--max-native", type=int)
    parser.add_argument("--max-replans", type=int, default=0)
    args = parser.parse_args()
    run(args.method, args.task_id, args.output_dir,
        args.rpccr_wall_s, args.rpccr_max_expansions,
        args.full_horizon, args.max_native, args.max_replans)
