from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "runs/v2281_strong_common_comparison"
FORMAL = RUN / "formal"
OUT = RUN / "paper_tables"
FIG = ROOT / "docs/figures"
OUT.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

TASKS = json.loads(
    (ROOT / "runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json").read_text()
)["tasks"]
TASK_BY_ID = {row["task"]["task_id"]: row["task"] for row in TASKS}
TASK_IDS = [f"common_{index:02d}" for index in range(1, 13)]
METHODS = ["DWA", "RPP", "MPPI"]


def read_result(method: str, task_id: str) -> dict | None:
    path = FORMAL / method / task_id / "FORMAL_RESULT.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def row(method: str, task_id: str) -> dict:
    task = TASK_BY_ID[task_id]
    result = read_result(method, task_id)
    if result is None:
        return {
            "method": method,
            "task_id": task_id,
            "case_id": task["case_id"],
            "phase": task["phase"],
            "status": "UNEXECUTED",
            "strict_arrival": False,
            "recorded_native": "",
            "solver_calls": "",
            "replay_pass": False,
            "independent_audit_pass": False,
            "minimum_clearance_m": "",
            "bad_contacts": "",
            "scientific_endpoint_usable": False,
            "engineering_evidence_usable": False,
            "note": "No formal task record",
        }
    replay = result.get("replay", {})
    audit = result.get("independent_audit", {})
    complete = bool(
        result.get("complete_record")
        and replay.get("passed") is True
        and audit.get("passed") is True
        and result.get("remote_source_barrier") is True
    )
    return {
        "method": method,
        "task_id": task_id,
        "case_id": task["case_id"],
        "phase": task["phase"],
        "status": result.get("classification", "UNKNOWN"),
        "strict_arrival": bool(result.get("arrival", False)),
        "recorded_native": result.get("recorded_native", ""),
        "solver_calls": result.get("solver_calls", ""),
        "replay_pass": replay.get("passed") is True,
        "independent_audit_pass": audit.get("passed") is True,
        "minimum_clearance_m": result.get("minimum_clearance_m", ""),
        "bad_contacts": result.get("bad_contacts", ""),
        "scientific_endpoint_usable": bool(result.get("arrival", False)),
        "engineering_evidence_usable": complete,
        "note": "Strict whole-goal arrival absent" if not result.get("arrival", False) else "",
    }


rows = [row(method, task_id) for method in METHODS for task_id in TASK_IDS]
with (OUT / "V2281_FORMAL_TASK_TABLE.csv").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

summary = {}
for method in METHODS:
    method_rows = [item for item in rows if item["method"] == method]
    summary[method] = {
        "attempted": len(method_rows),
        "arrivals": sum(item["strict_arrival"] for item in method_rows),
        "technical_censors": sum(item["status"] == "TECHNICAL_CENSOR" for item in method_rows),
        "valid_refusals": sum(item["status"] == "VALID_REFUSAL" for item in method_rows),
        "unexecuted": sum(item["status"] == "UNEXECUTED" for item in method_rows),
        "complete_records": sum(item["engineering_evidence_usable"] for item in method_rows),
        "replay_passes": sum(item["replay_pass"] for item in method_rows),
        "independent_audit_passes": sum(item["independent_audit_pass"] for item in method_rows),
        "mean_minimum_clearance_m": (
            sum(float(item["minimum_clearance_m"]) for item in method_rows)
            / len(method_rows)
        ),
        "scientific_endpoint_usable": False,
        "engineering_evidence_usable": all(
            item["engineering_evidence_usable"] for item in method_rows
        ),
    }

# RP-CCR has no formal task denominator in V2281 because live output mapping was not qualified.
summary["RP-CCR"] = {
    "attempted": 0,
    "arrivals": 0,
    "technical_censors": 0,
    "valid_refusals": 0,
    "unexecuted": 12,
    "complete_records": 0,
    "replay_passes": 0,
    "independent_audit_passes": 0,
    "mean_minimum_clearance_m": None,
    "scientific_endpoint_usable": False,
    "engineering_evidence_usable": False,
}
(OUT / "V2281_METHOD_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n")

# The compact paper table deliberately separates formal outcome from evidence quality.
lines = [
    "# V2281 strong-comparison evidence table",
    "",
    "The V2281 primary endpoint is strict whole-task arrival. Engineering evidence quality is reported separately from that endpoint.",
    "",
    "| Method | Formal tasks | Arrivals | Technical censors | Valid refusals | Unexecuted | Complete record/replay/audit | Scientific endpoint usable |",
    "|---|---:|---:|---:|---:|---:|---:|---|",
]
for method in ["RP-CCR", "DWA", "RPP", "MPPI"]:
    item = summary[method]
    lines.append(
        f"| {method} | {item['attempted']} | {item['arrivals']} | {item['technical_censors']} | "
        f"{item['valid_refusals']} | {item['unexecuted']} | "
        f"{item['complete_records']} | {'yes' if item['scientific_endpoint_usable'] else 'no'} |"
    )
lines += [
    "",
    "## Interpretation",
    "",
    "RPP and MPPI have 12/12 complete formal records with exact replay and independent audit, but all 12 tasks per method are technical censors with zero strict arrivals. These records support engineering evidence and failure-boundary reporting. They do not support an algorithm superiority claim or an arrival-rate comparison.",
    "",
    "DWA has the same 12-task development pattern in the V2281 record. Its results are engineering evidence only because all tasks are technical censors and the held-out pool was not frozen for a multi-method primary comparison.",
    "",
    "RP-CCR has no V2281 formal task denominator. Its live output mapping was not qualified, so it must remain outside the primary task comparison rather than being coded as zero success.",
    "",
    "The paired confidence interval and McNemar test are not estimable for strict arrival because every registered formal result is a technical censor with zero arrivals.",
]
(OUT / "V2281_PAPER_TABLES.md").write_text("\n".join(lines) + "\n")

# Make a static figure for the manuscript. It uses a neutral evidence/status encoding.
try:
    import matplotlib.pyplot as plt
    import numpy as np

    methods = ["DWA", "RPP", "MPPI"]
    arrivals = [summary[m]["arrivals"] for m in methods]
    censors = [summary[m]["technical_censors"] for m in methods]
    unexecuted = [summary[m]["unexecuted"] for m in methods]
    x = np.arange(len(methods))
    width = 0.24
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5), constrained_layout=True)
    axes[0].bar(x - width, arrivals, width, label="Strict arrival", color="#2a9d8f")
    axes[0].bar(x, censors, width, label="Technical censor", color="#e9c46a")
    axes[0].bar(x + width, unexecuted, width, label="Unexecuted", color="#bdbdbd")
    axes[0].set_xticks(x, methods)
    axes[0].set_ylim(0, 12.8)
    axes[0].set_ylabel("Tasks")
    axes[0].set_title("V2281 task accounting")
    axes[0].legend(frameon=False, fontsize=8)
    for xi in x:
        axes[0].text(xi - width, arrivals[xi] + 0.2, str(arrivals[xi]), ha="center", fontsize=8)
        axes[0].text(xi, censors[xi] + 0.2, str(censors[xi]), ha="center", fontsize=8)
        axes[0].text(xi + width, unexecuted[xi] + 0.2, str(unexecuted[xi]), ha="center", fontsize=8)

    complete = [summary[m]["complete_records"] for m in methods]
    replay = [summary[m]["replay_passes"] for m in methods]
    audit = [summary[m]["independent_audit_passes"] for m in methods]
    axes[1].bar(x - width, complete, width, label="Complete evidence", color="#264653")
    axes[1].bar(x, replay, width, label="Replay pass", color="#457b9d")
    axes[1].bar(x + width, audit, width, label="Independent audit", color="#8ab17d")
    axes[1].set_xticks(x, methods)
    axes[1].set_ylim(0, 12.8)
    axes[1].set_ylabel("Tasks")
    axes[1].set_title("Evidence closure")
    axes[1].legend(frameon=False, fontsize=8)
    fig.suptitle("V2281 strong comparison: outcome and evidence accounting")
    fig.savefig(FIG / "V2281_STRONG_COMPARISON_ACCOUNTING.png", dpi=220)
    fig.savefig(FIG / "V2281_STRONG_COMPARISON_ACCOUNTING.pdf")
    plt.close(fig)
except ImportError:
    (OUT / "FIGURE_NOT_GENERATED.json").write_text(
        json.dumps({"reason": "matplotlib unavailable"}, indent=2) + "\n"
    )
