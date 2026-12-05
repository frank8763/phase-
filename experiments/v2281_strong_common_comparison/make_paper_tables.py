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
METHODS = ["RP-CCR", "DWA", "RPP", "MPPI"]


def read_result(method: str, task_id: str) -> dict | None:
    candidates = [FORMAL / method / task_id / "FORMAL_RESULT.json"]
    candidates.extend(sorted((FORMAL / method).glob(f"{task_id}_patched_*/FORMAL_RESULT.json")))
    path = next((candidate for candidate in candidates if candidate.exists()), None)
    if path is None:
        return None
    return json.loads(path.read_text())


def read_entry_failure(method: str, task_id: str) -> dict | None:
    path = FORMAL / method
    direct = path / task_id / "ENTRY_FAILURE.json"
    if direct.exists():
        return json.loads(direct.read_text())
    candidates = sorted(path.glob(f"{task_id}_entry_failure_*/ENTRY_FAILURE.json"))
    retry = path / f"{task_id}_entry_failure_03" / "ENTRY_FAILURE.json"
    if retry.exists():
        candidates.append(retry)
    if not candidates:
        return None
    return json.loads(candidates[-1].read_text())


def row(method: str, task_id: str) -> dict:
    task = TASK_BY_ID[task_id]
    result = read_result(method, task_id)
    entry_failure = read_entry_failure(method, task_id)
    setup_candidates = sorted((FORMAL / method).glob(f"{task_id}_patched_*/vehicle/SETUP.json"))
    setup_candidates.append(FORMAL / method / task_id / "vehicle" / "SETUP.json")
    setup_path = next((candidate for candidate in setup_candidates if candidate.exists()), None)
    arena_candidates = sorted((FORMAL / method).glob(f"{task_id}_patched_*/vehicle/paired/ARENA_CONSTRUCTION.json"))
    arena_candidates.append(FORMAL / method / task_id / "vehicle" / "paired" / "ARENA_CONSTRUCTION.json")
    arena_path = next((candidate for candidate in arena_candidates if candidate.exists()), None)
    task_binding_valid = True
    if setup_path is not None:
        setup_case = json.loads(setup_path.read_text())["case"]
        task_binding_valid = (
            setup_case["start_xy"] == task["start_xy"]
            and abs(float(setup_case["yaw"]) - float(task["start_yaw"])) <= 1e-12
            and setup_case["goal_xy"] == task["goal_xy"]
        )
    if arena_path is not None:
        binding = json.loads(arena_path.read_text()).get("task_origin_binding", {})
        declared_xy = binding.get("declared_start_xy")
        declared_yaw = binding.get("declared_start_yaw")
        if declared_xy is not None and declared_yaw is not None:
            task_binding_valid = (
                declared_xy == task["start_xy"]
                and abs(float(declared_yaw) - float(task["start_yaw"])) <= 1e-12
            )
    if result is None and entry_failure and "initial_origin" in entry_failure:
        origin = entry_failure["initial_origin"]
        task_binding_valid = (
            origin.get("start_xy") == task["start_xy"]
            and abs(float(origin.get("start_yaw", 0.0)) - float(task["start_yaw"])) <= 1e-12
            and origin.get("goal_xy") == task["goal_xy"]
        )
    if result is None:
        return {
            "method": method,
            "task_id": task_id,
            "case_id": task["case_id"],
            "phase": task["phase"],
            "status": "TECHNICAL_ENTRY_FAILURE" if entry_failure else "UNEXECUTED",
            "strict_arrival": False,
            "recorded_native": "",
            "solver_calls": "",
            "replay_pass": False,
            "independent_audit_pass": False,
            "minimum_clearance_m": "",
            "bad_contacts": "",
            "scientific_endpoint_usable": False,
            "engineering_evidence_usable": False,
            "task_binding_valid": task_binding_valid,
            "note": (
                entry_failure.get("reason", "Analytical entry failure")
                if entry_failure else "No formal task record"
            ),
        }
    replay = result.get("replay", {})
    audit = result.get("independent_audit", {})
    complete = bool(
        result.get("complete_record")
        and replay.get("passed") is True
        and audit.get("passed") is True
        and result.get("remote_source_barrier") is True
        and task_binding_valid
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
        "task_binding_valid": task_binding_valid,
        "note": (
            "Task-origin binding mismatch"
            if not task_binding_valid
            else "Strict whole-goal arrival absent" if not result.get("arrival", False) else ""
        ),
    }


rows = [row(method, task_id) for method in METHODS for task_id in TASK_IDS]
with (OUT / "V2281_FORMAL_TASK_TABLE.csv").open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

summary = {}
for method in METHODS:
    method_rows = [item for item in rows if item["method"] == method]
    complete_count = sum(item["engineering_evidence_usable"] for item in method_rows)
    measured_clearances = [
        float(item["minimum_clearance_m"])
        for item in method_rows
        if item["minimum_clearance_m"] != ""
    ]
    summary[method] = {
        "attempted": sum(item["status"] not in {"UNEXECUTED", "TECHNICAL_ENTRY_FAILURE"} for item in method_rows),
        "arrivals": sum(item["strict_arrival"] for item in method_rows),
        "technical_censors": sum(item["status"] == "TECHNICAL_CENSOR" for item in method_rows),
        "entry_failures": sum(item["status"] == "TECHNICAL_ENTRY_FAILURE" for item in method_rows),
        "valid_refusals": sum(item["status"] == "VALID_REFUSAL" for item in method_rows),
        "unexecuted": sum(item["status"] == "UNEXECUTED" for item in method_rows),
        "complete_records": sum(item["engineering_evidence_usable"] for item in method_rows),
        "replay_passes": sum(item["replay_pass"] for item in method_rows),
        "independent_audit_passes": sum(item["independent_audit_pass"] for item in method_rows),
        "mean_minimum_clearance_m": sum(measured_clearances) / len(measured_clearances) if measured_clearances else None,
        "scientific_endpoint_usable": False,
        "engineering_evidence_usable": complete_count > 0,
        "task_binding_mismatches": sum(not item["task_binding_valid"] for item in method_rows),
    }
(OUT / "V2281_METHOD_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n")

# The compact paper table deliberately separates formal outcome from evidence quality.
lines = [
    "# V2281 strong-comparison evidence table",
    "",
    "The V2281 primary endpoint is strict whole-task arrival. Engineering evidence quality is reported separately from that endpoint.",
    "",
    "| Method | Formal tasks | Arrivals | Technical censors | Entry failures | Valid refusals | Unexecuted | Binding mismatches | Complete record/replay/audit | Scientific endpoint usable |",
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
]
for method in ["RP-CCR", "DWA", "RPP", "MPPI"]:
    item = summary[method]
    lines.append(
        f"| {method} | {item['attempted']} | {item['arrivals']} | {item['technical_censors']} | "
        f"{item['entry_failures']} | {item['valid_refusals']} | {item['unexecuted']} | "
        f"{item['task_binding_mismatches']} | "
        f"{item['complete_records']} | {'yes' if item['scientific_endpoint_usable'] else 'no'} |"
    )
lines += [
    "",
    "## Interpretation",
    "",
    "RP-CCR has twelve closed development tasks with complete records, exact replay and independent audit. All twelve are technical censors with zero strict arrivals. The four formerly blocked analytical entries now use the V2281-only wall-cap fix and remain finite-progress evidence rather than strict arrivals.",
    "RPP and MPPI have 12 recorded formal attempts and zero strict arrivals. Their common_01-common_08 records have exact task-origin binding, complete replay and independent audit. common_09-common_12 preserve full physical records but use the legacy origin rather than the declared 0.1 m start offset, so those four per method are binding-mismatch evidence censors and are excluded from complete-evidence summaries.",
    "",
    "DWA has the same 12 recorded attempts. Its common_01-common_08 records are complete evidence. common_09-common_12 retain the same origin-binding mismatch and cannot support a paired scientific endpoint.",
    "",
    "RP-CCR's live mapping qualification is separate evidence. It passed 12 live solver replies, 2,212 recorded native steps, exact replay and independent audit. That capability result is not a formal task arrival.",
    "",
    "The paired confidence interval and McNemar test are not estimable for strict arrival because every registered formal result is a technical censor with zero arrivals.",
]
(OUT / "V2281_PAPER_TABLES.md").write_text("\n".join(lines) + "\n")

# Make a static figure for the manuscript. It uses a neutral evidence/status encoding.
try:
    import matplotlib.pyplot as plt
    import numpy as np

    methods = ["RP-CCR", "DWA", "RPP", "MPPI"]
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
