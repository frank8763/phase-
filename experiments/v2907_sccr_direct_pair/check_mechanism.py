"""Check fixed-candidate motion/brake attribution with deterministic software data."""

from hashlib import sha256
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from experiments.v2855_confirmation_offline_runtime_adapters.budget import (
    DecisionBudget, PREDICTION_FLOOR_M, STOP_TICKS,
)
from experiments.v2907_sccr_direct_pair import mechanism, qualification


def software_certificate():
    moving = 5
    root = {"native_tick": STOP_TICKS, "body": [0.] * 5}
    commands = np.tile([.08, .01], (moving, 1))
    certificate = {"native": STOP_TICKS, "predicted_steps": moving + STOP_TICKS, "static_lower_m": .32,
                   "legal": True, "gear_sign_valid": True, "stopped": True, "admitted": True,
                   "poses_sha256": "pose_bytes", "controls_sha256": "control_bytes"}
    static = np.full(moving + STOP_TICKS + 1, .32)
    full = np.full_like(static, PREDICTION_FLOOR_M + .004)
    axis = full.copy()
    axis[-10] = PREDICTION_FLOOR_M - .004
    poses = np.zeros((len(static), 3))
    proof = {**certificate, "actor_lower_m": float(full.min())}
    bounds = lambda values: (np.column_stack((values, values)), np.column_stack((values, values)))
    calls = []

    def predict(runner, fixed, policy, public, measured, tape):
        assert measured == root and np.array_equal(tape[:moving], commands)
        assert np.array_equal(tape[moving:], np.zeros((STOP_TICKS, 2)))
        calls.append("single_fixed_prediction")
        return certificate, poses

    def from_forecast(field, path, centers, half_extent):
        assert path is poses and np.array_equal(half_extent, np.zeros((len(path), 2)))
        return centers[:, 0]

    frozen = SimpleNamespace(entry=SimpleNamespace(certify=predict), dynamic_proof=lambda *args: proof)
    shared = SimpleNamespace(GEOMETRY_PADDING=0., PADDING=0.)
    runner = SimpleNamespace(committed=SimpleNamespace(shared=shared, digest=lambda values: sha256(values.tobytes()).hexdigest()))
    policy = SimpleNamespace(Gate=lambda _: SimpleNamespace(footprint={}), pose_values=lambda *_: static,
                             motion_tracker=SimpleNamespace(paired_rectangle_clearance=from_forecast))
    budget = DecisionBudget(clock=lambda: 0.)
    record = {"motion_ticks": moving, "proof": proof}
    checked = mechanism.verify_candidate(frozen, runner, None, policy, {}, root, commands,
                                         record, bounds(full), bounds(axis), budget)
    assert calls == ["single_fixed_prediction"]
    assert checked["full_admitted"] and not checked["axis_admitted"]
    assert checked["first_actor_threshold_difference_offset"] == len(axis) - 10
    assert checked["first_actor_threshold_difference_segment"] == "brake"
    assert checked["axis_only"]["motion_m"] == float(full.min())
    assert checked["axis_only"]["brake_m"] == float(axis.min())
    try:
        mechanism.verify_candidate(frozen, runner, None, policy, {}, root, commands,
                                   {**record, "proof": {**proof, "poses_sha256": "different"}},
                                   bounds(full), bounds(axis), budget)
    except ValueError as error:
        assert "recorded physical command certificate" in str(error)
    else:
        raise AssertionError("The mechanism audit accepted different predicted pose bytes")
    return checked


def main():
    assert os.sched_getaffinity(0) == {6}
    brake = software_certificate()
    moving = brake["motion_ticks"]
    static = np.full(moving + STOP_TICKS + 1, .32)
    full = np.full_like(static, PREDICTION_FLOOR_M + .004)
    axis = full.copy()
    axis[2] = PREDICTION_FLOOR_M - .004
    motion = mechanism.compare_certificates(static, full, axis, moving, True)
    assert motion["first_actor_threshold_difference_offset"] == 2
    assert motion["first_actor_threshold_difference_segment"] == "motion"
    repeated = mechanism.compare_certificates(static, full, full, moving, True)
    assert repeated["full_admitted"] == repeated["axis_admitted"]
    assert repeated["first_actor_threshold_difference_offset"] is None
    blocked = mechanism.compare_certificates(static, full, axis, moving, False)
    assert not blocked["full_admitted"] and not blocked["axis_admitted"]
    assert blocked["first_actor_threshold_difference_segment"] == "motion"

    start = {"native_tick": STOP_TICKS, "measured_plant_sha256": "plant_state", "causal_history_sha256": "observations",
             "raw_frame_sha256": ["raw"], "caps": {"decision_seconds": 60}, "certificates": [brake]}
    secondary = {**start, "certificates": []}
    record = qualification.match_mechanism("D101_dynamic_A", {"RP-CCR": [start], "SCCR-CP": [secondary]})
    assert record["first_departure_shared"] and record["rp_ccr_same_candidate_checks"] == 1
    assert record["first_change"]["segment"] == "brake"
    wrong = {**secondary, "raw_frame_sha256": ["different"]}
    record = qualification.match_mechanism("D101_dynamic_A", {"RP-CCR": [start], "SCCR-CP": [wrong]})
    assert not record["first_departure_shared"]
    no_change = {**start, "certificates": [{**brake, **repeated}]}
    record = qualification.match_mechanism("D101_dynamic_A", {"RP-CCR": [no_change], "SCCR-CP": [secondary]})
    assert record["first_departure_shared"] and record["first_change"] is None and record["admission_changes"] == []

    route = [[-.3, 0., 0.], [.2, 0., 0.], [.2, .5, math.pi / 2]]
    turn = mechanism.entry_geometry(route, 0, [0.] * 5)
    assert turn["entry_turn_rad"] == math.pi / 2 and turn["entry_center_steer_rad"] > 0.
    assert turn["reference_heading_error_rad"] == 0.

    root = Path(__file__).resolve().parents[2]
    sources = (
        Path(__file__).resolve(), Path(mechanism.__file__).resolve(), Path(qualification.__file__).resolve(),
    )
    print(json.dumps({
        "status": "V2907_FIXED_CANDIDATE_MECHANISM_REHEARSED_OFFLINE",
        "first_difference_modes": ["motion", "brake", "none"],
        "same_command_pose_and_control_tape": True,
        "unchanged_fixture_and_other_rejection_retained": True,
        "altered_pose_hash_and_unmatched_raw_frame_rejected": True,
        "vehicle_native_solver_and_actor_calls": 0,
        "heldout_outcomes_read": 0,
        "source_sha256": {str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest() for path in sources},
    }, indent=2))


if __name__ == "__main__":
    main()
