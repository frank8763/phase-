"""Exercise the frozen analysis on unexecuted and synthetic ledgers only."""

from collections import Counter
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path

from analysis import analyze, holm, sign_p


ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "experiments/v2852_confirmation_redesign"
OUT = ROOT / "runs/v2856_confirmation_analysis_dry_run"


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rejected(callback):
    try:
        callback()
    except ValueError:
        return True
    raise AssertionError("Invalid ledger was accepted")


def main():
    assert os.sched_getaffinity(0) == {6}
    sources = read(DESIGN / "FREEZE_MANIFEST.json")["files"]
    for path, expected in sources.items():
        if sha(ROOT / path) != expected:
            raise ValueError(f"V2852 frozen input changed: {path}")
    layouts = read(DESIGN / "REGISTRATION.json")["layouts"]
    tasks = read(DESIGN / "TASKS.json")["tasks"]
    assignments = read(DESIGN / "ASSIGNMENTS.json")["assignments"]
    plan = read(DESIGN / "ANALYSIS_PLAN.json")
    prior = ROOT / "runs/v2851_confirmation_preparation_audit/BLIND_LEDGER.json"
    old = read(prior)["assignments"]
    assert Counter(row["classification"] for row in old) == {"unexecuted": 96}
    assert Counter(row["classification"] for row in assignments) == {"unexecuted": 672}
    assert not (ROOT / "runs/v2852_confirmation_redesign/QUEUE.once").exists()

    def run(rows):
        return analyze(layouts, tasks, assignments, rows, plan)

    def outcome(row, label, audited):
        return {"assignment_id": row["assignment_id"], "classification": label,
                "independent_audit_complete": audited}

    frozen = [outcome(row, row["classification"], False) for row in assignments]
    actual = run(frozen)
    assert actual["registered_assignment_count"] == 672
    assert actual["registered_primary_arms"] == actual["unknown_primary_arms"] == 320
    assert not actual["confirmatory_tests_performed"]
    assert all(row["all_layout_identification_bounds"] == [-1., 1.]
               for row in actual["primary"].values())

    # All held-out full RP-CCR dynamic arms arrive. RPP twins that result,
    # DWA never arrives, and MPPI matches only phase A on every layout.
    # Leave development, static and axis-only rows unexecuted deliberately.
    conditions = {task["task_id"]: task["condition"] for task in tasks}
    complete = []
    for row in assignments:
        condition = conditions[row["task_id"]]
        if row["split"] == "held_out" and condition != "static" and row["method"] != "RP-CCR-AXIS":
            success = row["method"] in ("RP-CCR", "RPP") or (row["method"] == "MPPI" and condition == "dynamic_A")
            no_arrival = "safety_refusal" if row["method"] == "DWA" else "bounded_nonarrival"
            complete.append(outcome(row, "strict_arrival" if success else no_arrival, True))
        else:
            complete.append(outcome(row, "unexecuted", False))
    report = run(complete)
    assert report["unknown_primary_arms"] == 0 and report["confirmatory_tests_performed"]
    for name, effect in (("RPP", 0.), ("DWA", 1.), ("MPPI", .5)):
        row = report["primary"][name]
        assert row["complete_paired_layouts"] == 40
        assert row["ties"] == (40 if effect == 0 else 0)
        assert row["mean_among_complete_pairs"] == effect
        assert row["all_layout_identification_bounds"] == [effect, effect]
        assert row["mean_percentile_intervals"]["bonferroni"] == [effect, effect]
        assert row["p_exact_two_sided"] == (1 if effect == 0 else float(Fraction(1, 2**39)))
        assert row["p_holm_adjusted"] == (1 if effect == 0 else float(Fraction(3, 2**39)))
        assert row["directional_criterion_met"] is (effect > 0)
        assert row["practical_mean_criterion_met"] is (effect > 0)
    assert report["secondary_axis_ablation"]["all_layout_identification_bounds"] == [0., 1.]

    # Censor and omit different comparators' valid arms. All three tests
    # must be suppressed, even the contrast unaffected by these omissions.
    changed = {"H101_dynamic_A__DWA": "technical_censor", "H102_dynamic_B__MPPI": "unexecuted"}
    partial = [dict(row, classification=changed[row["assignment_id"]], independent_audit_complete=False)
               if row["assignment_id"] in changed else row for row in complete]
    incomplete = run(partial)
    assert incomplete["unknown_primary_arms"] == 2 and not incomplete["confirmatory_tests_performed"]
    assert all("p_holm_adjusted" not in row for row in incomplete["primary"].values())
    assert incomplete["primary"]["DWA"]["complete_paired_layouts"] == 39
    assert incomplete["primary"]["DWA"]["all_layout_identification_bounds"] == [.9875, 1.]
    assert incomplete["primary"]["RPP"]["complete_paired_layouts"] == 40
    assert incomplete["primary"]["MPPI"]["all_layout_identification_bounds"] == [.4875, .5]

    # Non-constant layout effects, with analytically known signs and mean.
    mixed = [dict(row, classification="bounded_nonarrival")
             if row["assignment_id"].startswith("H1") and row["assignment_id"].endswith("__RP-CCR")
             and "_dynamic_" in row["assignment_id"] else row for row in complete]
    mixed_report = run(mixed)
    d = mixed_report["primary"]["DWA"]
    assert (d["wins"], d["losses"], d["ties"], d["mean_among_complete_pairs"]) == (30, 0, 10, .75)
    assert d["mean_percentile_intervals"]["nominal_95"] == [.75, .75]
    assert d["p_exact_two_sided"] == float(Fraction(1, 2**29))
    assert sign_p(7, 1) == Fraction(18, 256)
    adjusted = holm({"a": Fraction(1, 100), "b": Fraction(12, 1000), "c": Fraction(2, 100)})
    assert set(adjusted.values()) == {Fraction(3, 100)}
    invalid = [dict(row, independent_audit_complete=False) if row["classification"] == "strict_arrival" else row
               for row in complete]
    negatives = {
        "missing_assignment": rejected(lambda: run(frozen[:-1])),
        "duplicate_assignment": rejected(lambda: run([*frozen, frozen[0]])),
        "valid_outcome_without_independent_audit": rejected(lambda: run(invalid)),
    }
    result = {
        "status": "FROZEN_ANALYSIS_DRY_RUN_PASSED",
        "phase_cpu": 6,
        "v2850_unexecuted": 96,
        "v2852_unexecuted": 672,
        "vehicle_steps": 0,
        "model_initializations": 0,
        "solver_calls": 0,
        "physical_replays": 0,
        "queue_once_created": False,
        "negative_ledger_checks": negatives,
        "frozen_actual_unexecuted_ledger": actual,
        "synthetic_non_evidence": {"complete": report, "partial": incomplete, "mixed": mixed_report},
        "sha256": {str(path.relative_to(ROOT)): sha(path) for path in (
            DESIGN / "FREEZE_MANIFEST.json", DESIGN / "ANALYSIS_PLAN.json", DESIGN / "ASSIGNMENTS.json",
            DESIGN / "REGISTRATION.json", DESIGN / "TASKS.json", prior,
            *(Path(__file__).parent / name for name in ("analysis.py", "rehearse.py", "PROTOCOL.md")),
        )},
    }
    raw = (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()
    assert len(raw) < 1024**2
    (OUT / "drive").mkdir(parents=True, exist_ok=False)
    with (OUT / "drive" / "RESULT.json").open("xb") as stream:
        stream.write(raw)
    print(f"{result['status']} ({len(raw)} bytes), 320 actual primary arms unexecuted")


if __name__ == "__main__":
    main()
