"""Verify paired first-response summaries with the registered layout identities and synthetic outcomes."""

from copy import deepcopy
from hashlib import sha256
import json
import math
import os
from pathlib import Path

from experiments.v2907_sccr_direct_pair.metrics import STAGE_ORDER, first_reaction
from experiments.v2907_sccr_direct_pair.paired_timing import analyze_with_timing
from experiments.v2907_sccr_direct_pair.timing_accounting import measure


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2907_sccr_direct_pair"


def window(seconds, *, complete=True):
    stages = STAGE_ORDER if seconds is not None else STAGE_ORDER[:1]
    events = [{"event": stage, "native_tick": 2200, "monotonic_ns": int(i * (seconds or 0) * 1e9 / 5)}
              for i, stage in enumerate(stages)]
    return {"endpoint": first_reaction(events, observation_complete=complete)}


def main():
    assert os.sched_getaffinity(0) == {6}
    registry_file = OUT / "REGISTRATION.json"
    raw = registry_file.read_bytes()
    digest = sha256(raw).hexdigest()
    receipt = json.loads((OUT / "PREPARATION_CHECKPOINT.json").read_bytes())
    assert digest == receipt["local_sha256"][str(registry_file.relative_to(ROOT))]
    registry = json.loads(raw)
    layouts = [entry["layout_id"] for entry in registry["layouts"]]
    def clocks(method):
        seconds = 2 if method == "RP-CCR" else 4
        events = [{"event": stage, "monotonic_ns": i * 1_000_000_000}
                  for i, stage in enumerate(STAGE_ORDER)]
        return measure([{"events": events}, {"events": events[:2]}], 10_000_000_000 + seconds * 1_000_000_000,
                       4400 + seconds * 5)

    records = {
        row["assignment_id"]: {
            "assignment_id": row["assignment_id"], "classification": "bounded_nonarrival",
            "independent_audit_complete": True, "reaction": window(2 if row["method"] == "RP-CCR" else 4),
            "time_accounting": clocks(row["method"]),
        }
        for row in registry["assignments"]
    }
    complete = analyze_with_timing(registry, records.values())
    assert complete["arrival"]["dynamic"]["test_run"]
    for condition, expected in (("static", 16), ("dynamic", 32)):
        summary = complete["reaction"][condition]
        assert summary["registered_task_pairs"] == summary["task_pairs_with_both_restricted_times"] == expected
        assert summary["layouts_with_all_paired_restricted_times"] == 16
        assert summary["rp_ccr_minus_sccr_cp_restricted_mean_seconds"] == -2.
        for method, task_wall in (("RP-CCR", 12.), ("SCCR-CP", 14.)):
            row = summary["per_method"][method]
            assert row["task_wall_median_seconds"] == task_wall
            assert row["arms_with_audited_time_accounting"] == expected
            assert row["clock_stage_totals"]["sensor_acquisition"] == {
                "recorded_decisions": 2 * expected, "wall_seconds": 2 * expected,
            }
            assert row["clock_stage_totals"]["candidate_certificate"] == {
                "recorded_decisions": expected, "wall_seconds": expected,
            }

    missing = deepcopy(records)
    no_response = f"{layouts[0]}_dynamic_A__SCCR-CP"
    technical = f"{layouts[1]}_dynamic_B__RP-CCR"
    missing[no_response]["reaction"] = window(None)
    missing[technical].update(classification="technical_censor", independent_audit_complete=False,
                              reaction=window(None, complete=False), time_accounting=None)
    mixed = analyze_with_timing(registry, missing.values())
    dynamic_arrival = mixed["arrival"]["dynamic"]
    assert not dynamic_arrival["test_run"] and "sign_p_two_sided" not in dynamic_arrival
    assert dynamic_arrival["all_layout_identification_bounds"] == [0., 1 / 32]
    reaction = mixed["reaction"]["dynamic"]
    assert reaction["registered_task_pairs"] == 32
    assert reaction["task_pairs_with_both_restricted_times"] == 31
    assert reaction["layouts_with_all_paired_restricted_times"] == 15
    assert reaction["matched_task_pairs_with_two_observed_responses"] == 30
    assert math.isclose(reaction["rp_ccr_minus_sccr_cp_restricted_mean_seconds"], -2. - 56 / 30)
    rpccr = reaction["per_method"]["RP-CCR"]
    sccr = reaction["per_method"]["SCCR-CP"]
    assert rpccr["missing_response_windows"] == 1 and rpccr["no_response_by_60_seconds"] == 0
    assert rpccr["arms_with_audited_time_accounting"] == 31
    assert rpccr["matched_response_median_seconds"] == rpccr["matched_response_p95_seconds"] == 2.
    assert sccr["known_response_windows"] == 32 and sccr["no_response_proportion_among_known"] == 1 / 32
    assert sccr["matched_response_median_seconds"] == sccr["matched_response_p95_seconds"] == 4.

    missing[technical]["reaction"] = window(None)
    try:
        analyze_with_timing(registry, missing.values())
    except ValueError as error:
        assert "completed observation window" in str(error)
    else:
        raise AssertionError("A technical interruption was converted into a 60-second nonresponse")

    sources = [Path(__file__).resolve().with_name(name) for name in
               ("check_paired_timing.py", "paired_timing.py", "metrics.py", "timing_accounting.py")]
    sources.append(ROOT / "experiments/v2856_confirmation_analysis_dry_run/analysis.py")
    print(json.dumps({
        "status": "PAIRED_REACTION_READOUT_VERIFIED_OFFLINE",
        "scope": "registered V2907 identities with synthetic timings and outcome flags",
        "registered_arms": len(records),
        "positive_cases": ["all_windows_observed", "no_response_and_technical_censor"],
        "technical_nonresponse_imputation_rejected": True,
        "audited_task_wall_simulation_and_stage_accounting": True,
        "primary_arrival_test_suppressed_on_missingness": True,
        "registration_sha256": digest,
        "source_sha256": {str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest() for path in sources},
        "heldout_outcomes_read": 0,
        "actual_timing_measurements": 0,
        "vehicle_calls": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
