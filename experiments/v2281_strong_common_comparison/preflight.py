"""Bounded, zero-step preparation check for the strong comparison cohort.

This deliberately performs no model construction, solver call, physics step,
replay, or vehicle launch.  It records the exact blockers that must be
resolved before a method can enter the new cohort.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXP = Path(__file__).resolve().parent
RUN = ROOT / "runs" / "v2281_strong_common_comparison"
RUN.mkdir(parents=True, exist_ok=True)

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def file_record(rel: str) -> dict:
    p = ROOT / rel
    if p.is_file():
        return {"path": rel, "kind": "file", "exists": True,
                "sha256": sha(p), "bytes": p.stat().st_size}
    if p.is_dir():
        entries = sorted(x for x in p.rglob("*") if x.is_file())
        return {"path": rel, "kind": "directory", "exists": True,
                "file_count": len(entries),
                "tree_sha256": hashlib.sha256(
                    "\n".join(f"{x.relative_to(p)}:{sha(x)}" for x in entries).encode()
                ).hexdigest()}
    return {"path": rel, "kind": "missing", "exists": False,
            "sha256": None, "bytes": None}

def main() -> int:
    now = datetime.now(timezone.utc)
    local = now.astimezone()
    window = {
        "window_id": "v2281-qualification-01",
        "started": local.isoformat(),
        "new_start_cutoff": (local + timedelta(minutes=90)).isoformat(),
        "close_deadline": (local + timedelta(minutes=120)).isoformat(),
        "automatic_renewal": False,
        "vehicle_tasks_started": 0,
    }
    methods = {
        "RP-CCR": [
            "experiments/v1810_rpccr_common_phase",
            "docs/RPCCR_MAINLINE_CONTRACT_20261109.md",
        ],
        "DWA": [
            "experiments/v1806_dwa_common_phase",
            "docs/DWA_COMMON_PHASE_V1806_REPORT.md",
        ],
        "RPP": [
            "experiments/v1978_rpp_first_common_round",
            "docs/RPP_COMMON01_LAUNCH_20261125.md",
        ],
        "MPPI": [
            "experiments/v2032_mppi_first_common_parallel",
            "docs/FIVE_ALGORITHM_PARALLEL_PREPARATION_20261126.md",
        ],
    }
    evidence = {name: [file_record(x) for x in paths]
                for name, paths in methods.items()}
    ps = subprocess.run(
        ["ps", "-eo", "pid=,comm=,args="],
        cwd=ROOT, text=True, capture_output=True, check=True,
    )
    phase_processes = [line.strip() for line in ps.stdout.splitlines()
                       if any(k in line for k in ("run_phase", "v2281", "strong_common"))]
    blockers = {
        "new_shared_source_bundle": "missing",
        "live_sensor_producer": "not_qualified",
        "uniform_output_mapping": "not_qualified",
        "capability_task": "not_run",
        "independent_audit_and_remote_barrier": "not_run",
        "holdout_tasks": "not_frozen_until_all_registered_methods_qualify",
    }
    result = {
        "protocol": "experiments/v2281_strong_common_comparison/PROTOCOL.md",
        "status": "PREPARATION_BLOCKED_BEFORE_VEHICLE_START",
        "window": window,
        "candidate_methods": list(methods),
        "candidate_evidence": evidence,
        "phase_processes_matching_new_scope": phase_processes,
        "stage_accessed": False,
        "models_constructed": 0,
        "solver_calls": 0,
        "physics_steps": 0,
        "replays": 0,
        "independent_audits": 0,
        "formal_tasks_started": 0,
        "blockers": blockers,
        "historical_ledgers_merged": False,
        "created": local.isoformat(),
        "preflight_source_sha256": sha(EXP / "preflight.py"),
    }
    (RUN / "WINDOW.json").write_text(json.dumps(window, indent=2) + "\n")
    (RUN / "PREPARATION_CHECKPOINT.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps({"status": result["status"],
                      "window": window["window_id"],
                      "formal_tasks_started": 0,
                      "blockers": blockers}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
