"""Require the registered exercise and independent evidence on all public pairs."""

import json
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2855_confirmation_offline_runtime_adapters.budget import PREDICTION_FLOOR_M, STOP_TICKS
from experiments.v2907_sccr_direct_pair.actor_binding import hash_file
from experiments.v2907_sccr_direct_pair.capture import PAIR, save
from experiments.v2907_sccr_direct_pair.metrics import METHODS, VALID_OUTCOMES
from experiments.v2907_sccr_direct_pair.registered_inputs import QUALIFICATION_TASKS


def match_mechanism(task, reports):
    """Keep four fixture rows, including fixtures without an admission change."""
    first, second = [{row["native_tick"]: row for row in reports.get(method, ())} for method in METHODS]
    fields = ("measured_plant_sha256", "causal_history_sha256", "raw_frame_sha256", "caps")
    matched = sorted(tick for tick in first.keys() & second.keys()
                     if all(first[tick][key] == second[tick][key] for key in fields))
    changes, checked = [], 0
    for tick, decision in sorted(first.items()):
        for row in decision["certificates"]:
            assert row["minimum_clearance_floor_m"] == PREDICTION_FLOOR_M and row["brake_ticks"] == STOP_TICKS
            if row["axis_admitted"] is not None:
                checked += 1
                if row["full_admitted"] != row["axis_admitted"]:
                    offset = row["first_actor_threshold_difference_offset"]
                    stage = row["first_actor_threshold_difference_segment"]
                    assert offset is not None and stage in ("motion", "brake")
                    changes.append({"origin_native": tick, "motion_ticks": row["motion_ticks"],
                                    "first_difference_native": tick + offset, "segment": stage,
                                    "full_admitted": row["full_admitted"], "axis_admitted": row["axis_admitted"],
                                    "command_tape_sha256": row["command_tape_sha256"],
                                    "predicted_poses_sha256": row["predicted_poses_sha256"],
                                    "predicted_controls_sha256": row["predicted_controls_sha256"]})
    return {"task_id": task, "matched_measured_decision_ticks": matched,
            "first_departure_shared": STOP_TICKS in matched, "rp_ccr_same_candidate_checks": checked,
            "admission_changes": changes, "first_change": min(
                changes, key=lambda row: (row["origin_native"], row["first_difference_native"]), default=None)}


def verify(closure):
    witnesses, gaps, mechanisms = [], [], {}
    sccr_wait_covered = False
    ordered = [f"{task}__{method}" for task in QUALIFICATION_TASKS for method in METHODS]
    assert closure["closed"] and [row["assignment_id"] for row in closure["arms"]] == ordered
    for arm in closure["arms"]:
        assignment = arm["assignment_id"]
        scope = ROOT / arm["scope"]
        receipt_path = scope / "ESCROW/REMOTE_CLOSURE.json"
        receipt = inputs.read(receipt_path)
        assert hash_file(receipt_path) == arm["receipt_sha256"] and receipt["release_id"] == arm["release_id"]
        assert receipt["draft"] and receipt["verified_members"] > 0 and receipt["verified_blocks"] > 0
        terminal_path = scope / "ESCROW/TERMINAL_READBACK.json"
        assert hash_file(terminal_path) == receipt["terminal_sha256"]
        terminal = inputs.read(terminal_path)
        assert terminal["assignment_id"] == assignment
        task, method = assignment.split("__")
        finding = {"assignment_id": assignment, "receipt_sha256": arm["receipt_sha256"],
                   "classification": terminal["classification"]}
        if terminal["classification"] not in VALID_OUTCOMES:
            gaps.append({"assignment_id": assignment, "reason": "no_independently_complete_vehicle_tape"})
            witnesses.append(finding)
            continue
        assert terminal["independent_audit_complete"] and terminal["native"]["retained_stop_verified"]
        if terminal["native"]["vehicle_response"] is None or terminal["native"]["first_applied_native_tick"] is None:
            gaps.append({"assignment_id": assignment, "reason": "no_observed_applied_command_and_five_step_speed_response"})
        drive = scope / "drive"
        assert hash_file(drive / "PAIR_AUDIT.json") == terminal["pair_audit_sha256"]
        details = inputs.read(drive / "PAIR_AUDIT.json")
        assert details["passed"] and details["independent_process"]
        if method == "SCCR-CP" and (details["paired_prefix"] or {}).get("prefix_native_ticks") != STOP_TICKS:
            gaps.append({"assignment_id": assignment, "reason": "common_raw_sensor_and_native_prefix_missing"})
        mechanism = drive / "MECHANISM.json"
        assert hash_file(mechanism) == details["mechanism_sha256"]
        diagnostic = inputs.read(mechanism)
        assert diagnostic["assignment_id"] == assignment and diagnostic["independent_process"]
        assert all(diagnostic[key] == 0 for key in ("new_actor_forwards", "new_vehicle_steps", "new_native_proposals"))
        mechanisms.setdefault(task, {})[method] = diagnostic["decisions"]
        finding["mechanism_sha256"] = details["mechanism_sha256"]
        if "_dynamic_" in task:
            journal = drive / "DECISIONS.jsonl"
            assert hash_file(journal) == terminal["decision_journal_sha256"]
            with journal.open() as stream:
                events = [json.loads(line) for line in stream]
            waits = [row["end_tick"] for row in events if row["kind"] == "wait"]
            resumed = {row["tick"] for row in events if row["kind"] in ("sccr_proposal", "native_proposal")}
            finding["wait_followed_by_proposal"] = sorted(resumed.intersection(waits))
            if method == "SCCR-CP":
                sccr_wait_covered |= bool(finding["wait_followed_by_proposal"])
                commits = [row["tick"] for row in events
                           if row["kind"] == "sccr_applied_memory" and row["segment"] == "complete_stop"]
                finding["post_stop_memory_ends"] = commits
                if commits != [terminal["vehicle_steps"]]:
                    gaps.append({"assignment_id": assignment, "reason": "missing_complete_stop_memory_readback"})
        witnesses.append(finding)
    if not sccr_wait_covered:
        gaps.append({"reason": "no_dynamic_fixture_exercised_sccr_proposal_after_common_wait"})
    fixture_report = [match_mechanism(task, mechanisms.get(task, {})) for task in QUALIFICATION_TASKS]
    for row in fixture_report:
        if not row["first_departure_shared"]:
            gaps.append({"task_id": row["task_id"], "reason": "no_matched_measured_departure"})
        if "_dynamic_" in row["task_id"] and not row["rp_ccr_same_candidate_checks"]:
            gaps.append({"task_id": row["task_id"], "reason": "no_causal_same_candidate_dynamic_certificate"})
    return witnesses, fixture_report, gaps


def main():
    assert os.sched_getaffinity(0) == {6}
    closure = PAIR / "QUALIFICATION_CAPTURE_CLOSED.json"
    witnesses, fixtures, gaps = verify(inputs.read(closure))
    capture_sha = hash_file(closure)
    mechanism = PAIR / "QUALIFICATION_MECHANISM_AUDIT.json"
    mechanism_report = {"passed": all(row["first_departure_shared"] and (
                        "_dynamic_" not in row["task_id"] or row["rp_ccr_same_candidate_checks"]) for row in fixtures),
                        "independent_process": True, "qualification_capture_sha256": capture_sha,
                        "fixtures": fixtures}
    if not mechanism.exists():
        save(mechanism, mechanism_report)
    else:
        assert inputs.read(mechanism) == mechanism_report
    result = {"passed": not gaps, "registered_arms": 8, "arms": witnesses, "gaps": gaps,
              "qualification_capture_sha256": capture_sha, "mechanism_audit_sha256": hash_file(mechanism)}
    path = PAIR / ("QUALIFICATION_PASS.json" if result["passed"] else "QUALIFICATION_EVIDENCE_GAP.json")
    if not path.exists():
        save(path, result)
    elif result["passed"]:
        assert inputs.read(path) == result


if __name__ == "__main__":
    main()
