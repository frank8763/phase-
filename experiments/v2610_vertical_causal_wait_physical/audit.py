"""Audit the inherited trace, the certified wait and the new measured switch."""
from pathlib import Path
import sys

import numpy as np

from dispatch import EXP, HERE, PARENT_DRIVE, PRIOR_END, STOP, WAIT, load


runner = load(HERE / "run.py", "phase_2610_frozen_wait_audit")


def main(drive):
    modules = runner.committed.reference.modules()
    driver, dense, _, _ = modules
    setup = runner.read(drive / "vehicle/SETUP.json")
    previous = runner.read(PARENT_DRIVE / "CAUSAL_AUDIT.json")
    assert previous["passed"] and previous["physical_steps"] == PRIOR_END
    saved, trace, state, packets, commands, contacts = runner.worker.prefix.recorded_vehicle(
        drive / "vehicle", setup, dense)
    original = runner.read(PARENT_DRIVE / "vehicle/BODY_COMMANDS.json")
    assert len(commands) == len(trace["qpos"]) and len(contacts) == len(commands) + 1
    assert [row[1:] for row in commands[:PRIOR_END]] == [row[1:] for row in original]
    assert [row["native_tick"] for row in packets] == list(range(0, len(commands) + 1, 5))
    assert trace["clearance"].min() >= .15 - 1e-8 and trace["self_margin"].min() >= -1e-10
    assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03
    assert abs(trace["qvel"][-50:, 5]).max() <= .03
    runner.reproduce(saved, commands[:PRIOR_END])
    runner.worker.prefix.match_recorded(saved, trace, contacts, PARENT_DRIVE / "vehicle", PRIOR_END, True)
    entry, fallback = runner.initial_certificate(saved, setup, modules)
    assert entry == runner.read(drive / "WAIT_DECISION.json")
    at_switch = PRIOR_END + WAIT
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[PRIOR_END:at_switch])
    runner.committed.advance(saved, np.zeros((WAIT, 2)))
    switch, actual_authority = runner.switch_certificate(saved, setup, modules, entry["command"])
    assert switch == runner.read(drive / "SWITCH_DECISION.json")
    move = switch["advance_native"]
    assert len(commands) == at_switch + move + STOP
    assert all(row[1:3] == switch["command"] and not row[5] for row in commands[at_switch:at_switch + move])
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[-STOP:])
    if move:
        runner.committed.advance(saved, np.broadcast_to(switch["command"], (move, 2)))
    runner.committed.advance(saved, np.zeros((STOP, 2)))
    assert saved.count == len(commands) and saved.maximum_ctrl_error <= 1e-8

    sensor = load(EXP / "v2551_vertical_common_full_stop_departure/audit.py", "phase_2610_sensor_audit")
    sensor.check_sensor_prefix(packets, setup["actor"], setup, trace, state, runner.worker.exact)
    poses = runner.committed.shared.poses(trace["qpos"])
    import policy

    field = policy.Gate(setup).footprint
    shared = runner.committed.shared

    def check(authority, end):
        origin, predicted, tube, minimum = authority
        assert origin < end <= origin + len(predicted) - 1 and minimum >= runner.scoped.FLOOR
        lower, upper = (tube[name][:, 0] for name in ("lo", "hi"))
        truth = runner.worker.exact.actor_at(
            setup["actor"], trace["time"][origin - 1] + setup["dt"] * np.arange(len(lower)))
        gap = float(max(0., np.maximum(lower - truth, truth - upper).max()))
        static = policy.pose_values(field, predicted) - shared.GEOMETRY_PADDING
        actor = policy.motion_tracker.paired_rectangle_clearance(
            field, predicted, (lower + upper) / 2, (upper - lower) / 2) - shared.PADDING
        bound = np.minimum(static, actor)
        assert abs(float(bound.min()) - minimum) <= 1e-10
        section = slice(1, end - origin + 1)
        actual = poses[origin:end]
        delta = actual[:, 2] - predicted[section, 2]
        error = np.linalg.norm(actual[:, :2] - predicted[section, :2], axis=1) + (
            np.hypot(.44, .375) * abs(np.arctan2(np.sin(delta), np.cos(delta))))
        reserve = float((bound[section] - .15 - error).min())
        assert gap <= 1e-7 and reserve >= 0., (gap, reserve, origin, end)
        return {"begin_native": origin, "end_native": end, "minimum_physical_reserve_m": reserve,
                "actor_coverage_gap_m": gap}

    spans = [check(fallback, at_switch if move else len(commands))]
    if move:
        spans.append(check(actual_authority, len(commands)))
    driver.pilot.write(drive / "CAUSAL_AUDIT.json", {
        "passed": True, "physical_steps": len(commands), "matched_prefix_native": PRIOR_END, "spans": spans,
        "minimum_physical_reserve_m": min(previous["minimum_physical_reserve_m"],
                                          *(row["minimum_physical_reserve_m"] for row in spans)),
        "maximum_actor_coverage_gap_m": max(previous["maximum_actor_coverage_gap_m"],
                                           *(row["actor_coverage_gap_m"] for row in spans)),
        "actuator_reconstruction_error": saved.maximum_ctrl_error, "verified_sensor_packets": len(packets)})
    driver.pilot.write(drive / "TRAJECTORY_AUDIT.json", {
        "passed": True, "physical_steps": len(commands), "full_stop_native": STOP,
        "verified_wait_native": WAIT, "verified_motion_native": move})


if __name__ == "__main__":
    main(Path(sys.argv[1]))
