"""Audit paper claims against the verified static and dynamic ledgers."""
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
STATIC = RUNS / "v2814_staggered_static_four_methods/SUMMARY/drive/RESULT.json"
DYNAMIC = RUNS / "v2827_staggered_dynamic_readout/drive/RESULT.json"
PAPER = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"
REPORT = ROOT / "docs/paper_ras/working_20261126/NORTH_STAGGERED_CLAIM_AUDIT_20261207.md"


def read(path):
    return json.loads(path.read_bytes())


def main():
    assert os.sched_getaffinity(0) == {6}
    static = read(STATIC)["layouts"]["north_staggered_opening_negative_offset"]
    dynamic = read(DYNAMIC)
    arms = dynamic["arms"]
    four = dynamic["four_method_counts"]
    joined = dynamic["counts"]
    assert sum(four.values()) == 8
    assert sum(joined.values()) == 10
    assert four == {"strict_arrival": 1, "safety_refusal": 3,
                    "other_nonarrival": 4, "technical_censor": 0, "unexecuted": 0}
    assert joined == {"strict_arrival": 2, "safety_refusal": 4,
                      "other_nonarrival": 4, "technical_censor": 0, "unexecuted": 0}
    assert dynamic["new_vehicle_steps"] == dynamic["new_solver_calls"] == dynamic["new_replay_steps"] == 0
    assert all(row["minimum_clearance_m"] >= .15 for row in arms.values())
    assert all(row["classification"] != "technical_censor" for row in arms.values())
    assert all(dynamic["paired"][phase]["ablation_available"] for phase in ("positive", "negative"))
    assert all(dynamic["paired"][phase]["arrival_difference"] == 0 for phase in ("positive", "negative"))
    assert dynamic["mechanism"]["positive"]["matched_candidates"] == 91
    assert dynamic["mechanism"]["negative"]["matched_candidates"] == 13
    assert dynamic["mechanism"]["positive"]["different_admission"]
    assert dynamic["mechanism"]["negative"]["different_admission"]
    assert sum(row["classification"] == "strict_arrival" for row in static.values()) == 1
    assert "no population-level estimate of method superiority" in PAPER.read_text()

    report = """# North staggered claim audit

This is a zero-integral audit of the locked V2814 and V2827 records. It
does not add a trial, native proposal, solver call, replay step or formal
assignment.

| Evidence unit | Closed denominator | Strict arrivals | Safety refusals | Bounded nonarrivals | Technical censors | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|
| V2814 static four-method layout | 4 | 1 | 1 | 2 | 0 | 0 |
| V2827 dynamic four-method slots | 8 | 1 | 3 | 4 | 0 | 0 |
| V2827 joined ledger including two axis-only arms | 10 | 2 | 4 | 4 | 0 | 0 |

The observed registered outcomes support a phase-specific description. On
the north staggered dynamic layout, RP-CCR was the only strict arrival in
the negative actor phase, while all four baseline slots were non-arrivals
there. The positive phase had no strict arrival. This is one geometry with
two actor phases and is reported as a development comparison.

The equal-budget forecast ablation supports a mechanism observation on
matched histories. The full and axis-only arms shared 3,290 and 3,275
exact vehicle-prefix steps in the positive and negative phases. They
matched 91 and 13 candidate inputs. The full bound was higher for 45 and
7 matched requests, and each phase contained one matched admission
difference. Strict-arrival differences were zero in both phases. This
supports phase-specific admission evidence, not a measured whole-task
success advantage.

The paper must keep the following claims out of scope. These records do
not establish population-level algorithm superiority, unseen-layout or
unseen-actor generalization, equal realized compute, real-time performance,
hardware performance, or superiority of unmodified published
implementations. Native frontends, query schedules and realized solver
workloads remain disclosed per arm. The original V2824 technical censor
and its nine unexecuted slots remain in the historical ledger even though
V2825 and V2826 supply the derived ten-slot readout.
"""
    REPORT.write_text(report)
    result = {
        "passed": True,
        "new_vehicle_steps": 0,
        "new_solver_calls": 0,
        "new_replay_steps": 0,
        "new_formal_assignments": 0,
        "claims": {
            "registered_outcomes": True,
            "phase_specific_admission_mechanism": True,
            "population_superiority": False,
            "unseen_generalization": False,
            "equal_compute": False,
            "real_time": False,
            "hardware": False,
        },
        "denominators": {"static_v2814": 4, "dynamic_v2827_four_method": 8,
                         "dynamic_v2827_joined": 10},
        "ablation": {"positive_common_native": 3290, "negative_common_native": 3275,
                     "positive_matched_candidates": 91, "negative_matched_candidates": 13,
                     "positive_full_higher": 45, "negative_full_higher": 7,
                     "positive_arrival_difference": 0, "negative_arrival_difference": 0},
    }
    (OUT / "drive").mkdir(parents=True, exist_ok=True)
    (OUT / "drive/RESULT.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
