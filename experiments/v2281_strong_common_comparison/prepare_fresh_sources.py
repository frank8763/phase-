"""Prepare fresh V2281 source manifests; no runtime/model execution."""
from __future__ import annotations
import ast, hashlib, json, os, subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "runs" / "v2281_strong_common_comparison"
EXP = Path(__file__).resolve().parent

METHOD_ROOTS = {
    "RP-CCR": "experiments/v1810_rpccr_common_phase",
    "DWA": "experiments/v1806_dwa_common_phase",
    "RPP": "experiments/v1978_rpp_first_common_round",
    "MPPI": "experiments/v2032_mppi_first_common_parallel",
}
COMMON_FILES = [
    "experiments/v2182_fairness_mechanism_diagnosis/shared_interface.py",
    "experiments/v2182_fairness_mechanism_diagnosis/source_binding.py",
    "experiments/v2182_fairness_mechanism_diagnosis/shared_context_boundary.py",
    "experiments/v2155_sccr_full_observation_assembly/assemble.py",
    "experiments/v1331_common_static_map/PUBLIC_STATIC_GRID.json",
]

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def manifest(root_rel: str) -> dict:
    root = ROOT / root_rel
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in {".py", ".cpp", ".hpp", ".json"}:
            continue
        if path.suffix == ".py":
            ast.parse(path.read_text(), filename=str(path))
        files.append({"path": str(path.relative_to(ROOT)), "bytes": path.stat().st_size,
                      "sha256": sha(path)})
    raw = "\n".join(f"{x['path']}:{x['bytes']}:{x['sha256']}" for x in files).encode()
    return {"root": root_rel, "file_count": len(files),
            "tree_sha256": hashlib.sha256(raw).hexdigest(), "files": files}

def main() -> int:
    ps = subprocess.run(["ps", "-eo", "args="], text=True, capture_output=True, check=True)
    stage_lines = [x for x in ps.stdout.splitlines() if "stage" in x.lower() and "v2281" not in x.lower()]
    common = []
    for rel in COMMON_FILES:
        p = ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(rel)
        if p.suffix == ".py":
            ast.parse(p.read_text(), filename=str(p))
        common.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha(p)})
    bundles = {m: manifest(r) for m, r in METHOD_ROOTS.items()}
    result = {
        "protocol": "v2281_strong_common_comparison",
        "status": "FRESH_SOURCE_MANIFESTS_PREPARED_RUNTIME_UNQUALIFIED",
        "created": datetime.now(timezone.utc).astimezone().isoformat(),
        "cpu_assignment": {"RP-CCR": 0, "DWA": 1, "RPP": 2, "MPPI": 3},
        "bundles": bundles,
        "common_contract_files": common,
        "stage_process_matches": stage_lines,
        "stage_accessed": False,
        "models_constructed": 0,
        "optimizer_calls": 0,
        "native_controller_calls": 0,
        "physics_steps": 0,
        "replays": 0,
        "audits": 0,
        "formal_tasks_started": 0,
        "live_sensor_producer_qualified": False,
        "uniform_output_mapping_qualified": False,
        "capability_tasks_run": 0,
        "remote_source_barrier": False,
        "holdout_frozen": False,
        "historical_ledgers_merged": False,
        "next_gate": "one fresh source publication/readback and real live-input capability task per method",
        "preparation_sha256": sha(EXP / "prepare_fresh_sources.py"),
    }
    (RUN / "FRESH_SOURCE_MANIFESTS.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"status": result["status"], "methods": list(bundles),
                      "formal_tasks_started": 0, "stage_accessed": False}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
