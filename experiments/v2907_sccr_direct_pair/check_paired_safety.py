"""Exercise the paired native safety readout on the frozen V2907 assignments."""

from copy import deepcopy
from hashlib import sha256
import json
import math
import os
from pathlib import Path

from experiments.v2907_sccr_direct_pair.native_readout import read_native
from experiments.v2907_sccr_direct_pair.paired_safety import analyze_safety


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2907_sccr_direct_pair"


def complete(key, method):
    return {
        "assignment_id": key,
        "classification": "bounded_nonarrival",
        "independent_audit_complete": True,
        "native": {
            "exposure_native_steps": 4405, "clearance_observed_native_steps": 4405,
            "contact_observed_native_steps": 4405,
            "minimum_observed_native_clearance_m": .35 if method == "RP-CCR" else .31,
            "native_steps_below_measured_floor": 0, "obstacle_contact_events_including_reset": 0,
            "adverse_contact_events_including_reset": 0, "observed_safety_event": False,
            "retained_stop_verified": True, "first_applied_native_tick": 2200,
            "vehicle_response": {"onset_ticks": 3, "confirmed_ticks": 7},
            "first_command_to_strict_stop_sim_seconds": None,
        },
    }


def partial(assignment, *, event):
    terminal = {"assignment_id": assignment, "classification": "technical_censor",
                "independent_audit_complete": False}
    contact = [[1, 2, "robot_obstacle_contact", -.001]] if event else []
    clearance = .149 if event else .31
    terminal["native"] = read_native({"time": [.01], "qvel": [[0., 0.]], "clearance": [.4]},
                                     [[0., 0., 0., 0., 0., False]], [[], [], contact], terminal,
                                     failed_native_tick=2, failed_clearance_m=clearance)
    return terminal


def main():
    assert os.sched_getaffinity(0) == {6}
    registration = OUT / "REGISTRATION.json"
    raw = registration.read_bytes()
    receipt = json.loads((OUT / "PREPARATION_CHECKPOINT.json").read_bytes())
    digest = sha256(raw).hexdigest()
    assert digest == receipt["local_sha256"][str(registration.relative_to(ROOT))]
    registry = json.loads(raw)
    rows = {row["assignment_id"]: complete(row["assignment_id"], row["method"])
            for row in registry["assignments"]}
    layouts = [row["layout_id"] for row in registry["layouts"]]
    zero = analyze_safety(registry, rows.values())
    for name, total_pairs in (("static", 16), ("dynamic", 32)):
        report = zero[name]
        assert total_pairs == report["registered_task_pairs"] == report["complete_minimum_clearance_task_pairs"]
        assert report["complete_minimum_clearance_layout_pairs"] == 16
        assert math.isclose(report["rp_ccr_minus_sccr_cp_mean_minimum_clearance_m"], .04)
        event = report["rp_ccr_minus_sccr_cp_adverse_event_proportion"]
        upper = 1. - .05 ** (1. / 16)
        assert event["interval_method"] == "zero_event_layout_bound" and event["paired_95"] == [-upper, upper]
        assert report["zero_obstacle_contact_uncertainty"]["complete_paired_layouts"] == 16

    mixed = deepcopy(rows)
    positive = f"{layouts[0]}_dynamic_A__RP-CCR"
    unknown = f"{layouts[1]}_dynamic_B__RP-CCR"
    slow = f"{layouts[3]}_dynamic_A__RP-CCR"
    mixed[positive] = partial(positive, event=True)
    mixed[unknown] = partial(unknown, event=False)
    mixed[slow]["native"]["vehicle_response"] = None
    report = analyze_safety(registry, mixed.values())["dynamic"]
    assert report["registered_task_pairs"] == 32
    assert report["complete_minimum_clearance_task_pairs"] == 30
    assert report["complete_minimum_clearance_layout_pairs"] == 14
    event = report["rp_ccr_minus_sccr_cp_adverse_event_proportion"]
    assert event["complete_paired_layouts"] == 15
    assert event["mean_among_complete_pairs"] == 1 / 30
    assert event["all_layout_identification_bounds"] == [1 / 32, 2 / 32]
    focal = report["per_method"]["RP-CCR"]
    assert focal["registered_arms"] == 32
    assert focal["obstacle_contact_events_including_reset"] == focal["native_steps_below_measured_floor"] == 1
    assert focal["arms_with_observed_safety_event"] == 1 and focal["arms_with_verified_absence_of_safety_event"] == 30
    assert focal["minimum_observed_clearance_m"] == .149 and focal["speed_threshold_unobserved_after_command"] == [slow]
    assert report["zero_obstacle_contact_uncertainty"] is None

    mixed[unknown]["native"]["observed_safety_event"] = False
    try:
        analyze_safety(registry, mixed.values())
    except ValueError as error:
        assert "partial tape" in str(error)
    else:
        raise AssertionError("An interrupted observation cleared the safety endpoint")

    sources = [Path(__file__).resolve().with_name(name) for name in
               ("check_paired_safety.py", "paired_safety.py", "native_readout.py", "metrics.py")]
    sources.append(ROOT / "experiments/v2856_confirmation_analysis_dry_run/analysis.py")
    print(json.dumps({
        "status": "PAIRED_NATIVE_SAFETY_VERIFIED_OFFLINE",
        "scope": "registered V2907 assignments with synthetic complete and interrupted native readouts",
        "registered_arms": len(rows),
        "zero_contact_uncertainty_reported": True,
        "partial_positive_events_retained": True,
        "partial_absence_not_imputed": True,
        "registration_sha256": digest,
        "source_sha256": {str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest() for path in sources},
        "heldout_outcomes_read": 0,
        "vehicle_calls": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
