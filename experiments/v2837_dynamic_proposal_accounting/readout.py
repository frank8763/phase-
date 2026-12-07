"""Account for realized proposal calls in the six sealed dynamic comparisons."""

from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
from statistics import median


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
PAPER = ROOT / "docs/paper_ras/working_20261126"
REPORT = PAPER / "DYNAMIC_PROPOSAL_WORKLOAD_20261207.md"
SOURCE = ROOT / "experiments/v2830_dynamic_comparison_paper/readout.py"
LABELS = ("RP-CCR", "Axis-only RP-CCR", "RPP", "DWA", "MPPI")


def summary(arms):
    calls = [arm["solver_calls"] for arm in arms]
    return {
        "assignments": len(arms),
        "strict_arrivals": sum(arm["classification"] == "strict_arrival" for arm in arms),
        "proposal_calls": sum(calls),
        "minimum_calls": min(calls),
        "median_calls": median(calls),
        "maximum_calls": max(calls),
        "movement_native": sum(arm["movement_native"] for arm in arms),
        "minimum_measured_clearance_m": min(arm["minimum_clearance_m"] for arm in arms),
    }


def report(result):
    lines = [
        "# Recorded proposal calls in the six dynamic development layouts", "",
        "Each adapted system ran twelve registered phases across six layouts under the 2,100-step commitment cap. "
        "The table counts calls recorded by each arm's native proposal interface. Movement excludes the 2,200-step "
        "stationary prefix and 2,200-step brake on every arm. Both segments are included in each recorded trajectory.", "",
        "| Method | Assignments | Strict arrivals | Proposal calls | Calls per arm, median (range) | Movement steps | Minimum measured clearance (m) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for label, row in zip(LABELS, result["methods"].values()):
        lines.append(f"| {label} | {row['assignments']} | {row['strict_arrivals']} | {row['proposal_calls']} | "
                     f"{row['median_calls']:g} ({row['minimum_calls']}–{row['maximum_calls']}) | "
                     f"{row['movement_native']:,} | {row['minimum_measured_clearance_m']:.6f} |")
    lines.extend(["", "The matched RP-CCR variants used the same proposal frontend and registered ceilings. Full RP-CCR made "
                  "more calls in three phases, fewer in two and the same number in seven. In the two pairs with a strict "
                  "arrival only for full RP-CCR, the full and axis-only call counts were 8 and 6 in the east phase of "
                  "North, shifted west, and 6 and 11 in the negative phase of North, offset. The realized work behind a "
                  "single call depends on the method, and elapsed time and real-time control performance remain open.", "",
                  "The complete per-phase call and movement counts are in the saved readout. The source ledgers were independently "
                  "restored in V2836. [Layout and disposition table](DYNAMIC_METHOD_DISPOSITIONS_20261207.md) · "
                  "[Remote reconstruction](https://github.com/frank8763/phase-/releases/tag/phase-v2836-paper-archive-reconstruction-20261207)", ""])
    return "\n".join(lines)


def main():
    assert os.sched_getaffinity(0) == {6}
    spec = spec_from_file_location("phase_v2830", SOURCE)
    source = module_from_spec(spec)
    spec.loader.exec_module(source)
    verified = source.summarize()
    assert verified == source.read(source.OUT / "drive/RESULT.json")["layouts"]
    methods = {method: [] for method in source.METHODS}
    pairs = []
    for layout, (scope, _, phases) in source.SCOPES.items():
        arms = source.read(source.RUNS / scope / "RESULT.json")["arms"]
        for phase in phases:
            row = {method: arms[f"{phase}-{method}"] for method in methods}
            for method, arm in row.items():
                assert type(arm["solver_calls"]) is int and arm["solver_calls"] >= 0
                assert arm["stop_native"] == 2200
                assert arm["physical_steps"] == 4400 + arm["movement_native"]
                assert arm["minimum_clearance_m"] >= .15
                methods[method].append(arm)
            pairs.append({"layout": layout, "phase": phase, "arms": {
                method: {key: arm[key] for key in ("classification", "solver_calls", "movement_native")}
                for method, arm in row.items()}})
    by_method = {method: summary(rows) for method, rows in methods.items()}
    assert len(pairs) == 12 and all(row["assignments"] == 12 for row in by_method.values())
    assert [row["strict_arrivals"] for row in by_method.values()] == [5, 3, 3, 0, 0]
    differences = Counter()
    arrival_changes = []
    for pair in pairs:
        full, axis = (pair["arms"][method] for method in ("rp-ccr", "rp-ccr-axis"))
        a, b = full["solver_calls"], axis["solver_calls"]
        differences[(a > b) - (a < b)] += 1
        if full["classification"] == "strict_arrival" and axis["classification"] != "strict_arrival":
            arrival_changes.append((pair["layout"], pair["phase"], a, b))
    assert differences == {1: 3, -1: 2, 0: 7}
    assert arrival_changes == [("North, shifted west", "east", 8, 6), ("North, offset", "negative", 6, 11)]
    result = {"methods": by_method, "matched_phases": pairs,
              "source_ledgers": {layout: {key: row[key] for key in ("commit", "release", "ledger_sha256")}
                                 for layout, row in verified.items()},
              "full_vs_axis_calls": {"higher": differences[1], "lower": differences[-1], "equal": differences[0]},
              "new_vehicle_steps": 0, "new_native_queries": 0, "new_physical_replay_steps": 0,
              "new_formal_assignments": 0}
    drive = OUT / "drive"
    drive.mkdir(parents=True, exist_ok=False)
    (drive / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    with REPORT.open("x") as stream:
        stream.write(report(result))


if __name__ == "__main__":
    main()
