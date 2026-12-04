"""Register candidate identities without granting runtime qualification.

This is a metadata-only step. It does not import candidate modules, create a
model, call an optimizer, advance physics, or reserve a formal task slot.
"""
from __future__ import annotations
import hashlib, json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXP = Path(__file__).resolve().parent
RUN = ROOT / "runs" / "v2281_strong_common_comparison"

def digest_tree(path: Path) -> dict:
    files = sorted(p for p in path.rglob("*") if p.is_file())
    rows = []
    for p in files:
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        rows.append({"path": str(p.relative_to(ROOT)), "bytes": p.stat().st_size,
                     "sha256": h})
    raw = "\n".join(f"{x['path']}:{x['bytes']}:{x['sha256']}" for x in rows).encode()
    return {"root": str(path.relative_to(ROOT)), "file_count": len(rows),
            "tree_sha256": hashlib.sha256(raw).hexdigest(), "files": rows}

def main() -> None:
    candidates = {
        "RP-CCR": "experiments/v1810_rpccr_common_phase",
        "DWA": "experiments/v1806_dwa_common_phase",
        "RPP": "experiments/v1978_rpp_first_common_round",
        "MPPI": "experiments/v2032_mppi_first_common_parallel",
    }
    reg = {
        "protocol": "v2281_strong_common_comparison",
        "status": "REGISTERED_PENDING_REAL_QUALIFICATION",
        "registered_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "candidates": {name: digest_tree(ROOT / rel) for name, rel in candidates.items()},
        "formal_tasks_started": 0,
        "vehicle_steps": 0,
        "models_constructed": 0,
        "optimizer_calls": 0,
        "replays": 0,
        "audits": 0,
        "holdout_frozen": False,
        "historical_results_merged": False,
        "stage_accessed": False,
        "qualification_required": [
            "real source/dependency closure",
            "live measured-state and causal-sensor receipt",
            "uniform output and actuator mapping",
            "bounded capability task with complete stop",
            "exact replay and independent audit",
            "remote SHA readback and cleanup barrier",
        ],
    }
    out = RUN / "CANDIDATE_REGISTRY.json"
    out.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"status": reg["status"], "candidates": list(candidates),
                      "formal_tasks_started": 0}, ensure_ascii=False))

if __name__ == "__main__":
    main()
