"""Build a read-only V2281 gate matrix from closed historical evidence."""
from __future__ import annotations
import hashlib, json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "runs" / "v2281_strong_common_comparison"

def read(rel):
    p = ROOT / rel
    return json.loads(p.read_text()) if p.is_file() else None

def digest(rel):
    p = ROOT / rel
    if not p.is_file():
        return None
    return hashlib.sha256(p.read_bytes()).hexdigest()

historical = {
    "RP-CCR": "runs/v1810_rpccr_common_phase",
    "DWA": "runs/v1806_dwa_common_phase",
    "RPP": "runs/v1978_rpp_first_common_round",
    "MPPI": "runs/v2032_mppi_first_common_parallel",
}
rows = {}
for method, root in historical.items():
    source = read(f"{root}/SOURCE_QUALIFICATION.json") or {}
    completion = read(f"{root}/COMPLETION.json") or {}
    recovery = read(f"{root}/CURRENT_SOURCE_REMOTE_RECOVERY.json") or {}
    rows[method] = {
        "historical_scope": root,
        "historical_source_qualification_passed": source.get("passed"),
        "historical_source_closed": source.get("closed"),
        "historical_runtime_qualified": source.get("actual_runtime_qualified",
                                                       source.get("complete_runtime_qualified", False)),
        "historical_formal_closed": completion.get("closed"),
        "historical_formal_passed": completion.get("passed"),
        "historical_whole_navigation": completion.get("whole_navigation_passed"),
        "historical_remote_source_chain": recovery.get("all_frozen_members_remote_chain_covered"),
        "v2281_fresh_source_required": True,
        "v2281_capability_task": "NOT_RUN",
        "v2281_live_sensor": "NOT_QUALIFIED",
        "v2281_uniform_output_mapping": "NOT_QUALIFIED",
        "v2281_ready_to_start": False,
    }

out = {
    "protocol": "v2281_strong_common_comparison",
    "created": datetime.now(timezone.utc).astimezone().isoformat(),
    "status": "NO_METHOD_READY_FOR_FORMAL_START",
    "historical_scopes_reused_for_evidence_only": True,
    "old_once_reused": False,
    "formal_tasks_started": 0,
    "holdout_tasks_frozen": False,
    "stage_accessed": False,
    "methods": rows,
    "required_next_gate": [
        "fresh V2281 source bundle and real dependency closure",
        "common live measured-state/causal-sensor producer",
        "uniform actuator/output mapping",
        "one bounded capability task per method",
        "complete record, replay, independent audit and remote barrier",
    ],
    "historical_evidence_digests": {
        f"{root}/SOURCE_QUALIFICATION.json": digest(f"{root}/SOURCE_QUALIFICATION.json")
        for root in historical.values()
    },
}
(RUN / "METHOD_GATE_MATRIX.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
print(json.dumps({"status": out["status"], "formal_tasks_started": 0,
                  "ready_methods": [m for m, r in rows.items() if r["v2281_ready_to_start"]]}, ensure_ascii=False))
