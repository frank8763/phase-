"""Independently reconstruct each native route comparison arm."""
from pathlib import Path
import sys

import numpy as np

from dispatch import EXP, HERE, MOTION, PRIOR_END, ROOT_DRIVE, SCREEN, STOP, load


runner = load(HERE / "run.py", "phase_v2616_reattached_producer")


def main(drive, label):
    modules = runner.committed.reference.modules()
    driver, dense, _, _ = modules
    setup = runner.read(drive / "vehicle/SETUP.json")
    previous = runner.read(ROOT_DRIVE / "CAUSAL_AUDIT.json")
    assert previous["passed"] and previous["physical_steps"] == PRIOR_END
    saved, trace, initial, packets, commands, contacts = runner.worker.prefix.recorded_vehicle(
        drive / "vehicle", setup, dense)
    original = runner.read(ROOT_DRIVE / "vehicle/BODY_COMMANDS.json")
    assert len(commands) == len(trace["qpos"]) and len(contacts) == len(commands) + 1
    assert [row[1:] for row in commands[:PRIOR_END]] == [row[1:] for row in original]
    assert [row["native_tick"] for row in packets] == list(range(0, len(commands) + 1, runner.SCAN_STRIDE))
    assert trace["clearance"].min() >= .15 - 1e-8 and trace["self_margin"].min() >= -1e-10
    assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03
    assert abs(trace["qvel"][-50:, 5]).max() <= .03
    rear_controls = trace["ctrl"][PRIOR_END:, setup["actuator_ids"][2:]]
    assert np.min(rear_controls) >= -1e-10 and np.max(abs(rear_controls[-1])) <= 1e-10

    runner.reproduce(saved, commands[:PRIOR_END])
    runner.worker.prefix.match_recorded(saved, trace, contacts, ROOT_DRIVE / "vehicle", PRIOR_END, True)
    decision = runner.read(drive / "DEPARTURE_DECISION.json")
    expected = runner.read(SCREEN / "drive/RESULT.json")["routes"][label]
    hold, certificate, fallback, forward = runner.decision(saved, setup, modules, expected)
    assert hold == decision["standalone_brake"] and certificate == decision["motion_and_brake"]
    matching = runner.command_identity(expected["query"]) == runner.command_identity(decision["query"])
    certificate_match = certificate == expected["horizons"][str(MOTION)]["proof"]
    assert matching == decision["matching_query"] and certificate_match == decision["matching_certificate"]
    move = MOTION if matching and certificate_match and certificate["admitted"] else 0
    assert move == decision["motion_native"] and len(commands) == PRIOR_END + move + STOP
    authority = forward if move else fallback
    assert all(row[1:3] == decision["query"]["command"] and not row[5] for row in commands[PRIOR_END:PRIOR_END + move])
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[-STOP:])
    runner.reproduce(saved, commands[PRIOR_END:])
    assert saved.count == len(commands) and saved.maximum_ctrl_error <= 1e-8

    sensor = load(EXP / "v2551_vertical_common_full_stop_departure/audit.py", "phase_v2616_sensor_audit")
    sensor.check_sensor_prefix(packets, setup["actor"], setup, trace, initial, runner.worker.exact)
    origin, predicted, tube, minimum = authority
    assert origin == PRIOR_END and len(predicted) == move + STOP + 1 and minimum >= runner.scoped.FLOOR
    import policy

    field = policy.Gate(setup).footprint
    shared = runner.committed.shared
    lower, upper = (tube[name][:, 0] for name in ("lo", "hi"))
    truth = runner.worker.exact.actor_at(setup["actor"], trace["time"][origin - 1] + setup["dt"] * np.arange(len(lower)))
    gap = float(max(0., np.maximum(lower - truth, truth - upper).max()))
    static = policy.pose_values(field, predicted) - shared.GEOMETRY_PADDING
    actor = policy.motion_tracker.paired_rectangle_clearance(
        field, predicted, (lower + upper) / 2, (upper - lower) / 2) - shared.PADDING
    bound = np.minimum(static, actor)
    assert abs(float(bound.min()) - minimum) <= 1e-10
    actual = shared.poses(trace["qpos"])[origin:]
    delta = actual[:, 2] - predicted[1:, 2]
    error = np.linalg.norm(actual[:, :2] - predicted[1:, :2], axis=1) + (
        np.hypot(.44, .375) * abs(np.arctan2(np.sin(delta), np.cos(delta))))
    reserve = float((bound[1:] - .15 - error).min())
    assert gap <= 1e-7 and reserve >= 0., (gap, reserve)
    driver.pilot.write(drive / "CAUSAL_AUDIT.json", {
        "passed": True, "physical_steps": len(commands), "matched_prefix_native": PRIOR_END,
        "new_segment_reserve_m": reserve, "new_segment_actor_coverage_gap_m": gap,
        "minimum_physical_reserve_m": min(previous["minimum_physical_reserve_m"], reserve),
        "maximum_actor_coverage_gap_m": max(previous["maximum_actor_coverage_gap_m"], gap),
        "actuator_reconstruction_error": saved.maximum_ctrl_error, "verified_sensor_packets": len(packets)})
    driver.pilot.write(drive / "TRAJECTORY_AUDIT.json", {
        "passed": True, "physical_steps": len(commands), "verified_motion_native": move, "full_stop_native": STOP})


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
