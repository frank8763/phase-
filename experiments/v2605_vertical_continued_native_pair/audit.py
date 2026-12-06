"""Audit the verified carry-over prefix and fresh physical authority."""
from pathlib import Path
import sys

import numpy as np

from dispatch import ARMS, EXP, HERE, PARENT, PRIOR_END, STOP, load


worker = load(HERE / "run.py", "phase_native_continuation_from_tape")


def main(drive, label):
    prefix = worker.prefix
    refuge = prefix.refuge_for("west")
    modules = refuge.reference.modules()
    driver, dense, _, _ = modules
    parent = PARENT / label / "drive"
    inherited = worker.read(parent / "CAUSAL_AUDIT.json")
    task = worker.read(worker.scoped.ROUTE / "horizontal_west_limit/TASK.json")
    folder = drive / "vehicle"
    setup = worker.read(folder / "SETUP.json")
    saved, trace, state, packets, commands, contacts = prefix.recorded_vehicle(folder, setup, dense)
    old_commands = worker.read(parent / "vehicle/BODY_COMMANDS.json")
    assert inherited["passed"] and inherited["physical_steps"] == PRIOR_END
    assert len(commands) == len(trace["qpos"]) and len(contacts) == len(commands) + 1
    assert [row[1:] for row in commands[:PRIOR_END]] == [row[1:] for row in old_commands]
    assert [row["native_tick"] for row in packets] == list(range(0, len(commands) + 1, 5))
    assert trace["clearance"].min() >= .15 - 1e-8 and trace["self_margin"].min() >= -1e-10
    assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03
    assert abs(trace["qvel"][-50:, 5]).max() <= .03
    for command in commands[:PRIOR_END]:
        if saved.count % 5 == 0:
            saved.scan()
        saved.step(command[1], command[2], command[5])
    observation = saved.scan()
    prefix.match_recorded(saved, trace, contacts, parent / "vehicle", PRIOR_END, True)
    saved_decision = worker.read(drive / "NEXT_DECISION.json")
    query = saved_decision["query"]
    decision, certificate = worker.next_authority(saved, setup, task, modules, ARMS[label], query)
    assert {"query": query, **decision} == saved_decision
    move = decision["advance_native"]
    assert PRIOR_END + move + STOP == len(commands)
    assert all(row[1:3] == query["command"] and not row[5] for row in commands[PRIOR_END:PRIOR_END + move])
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[-STOP:])
    if move:
        worker.committed.advance(saved, np.broadcast_to(query["command"], (move, 2)))
    worker.committed.advance(saved, np.zeros((STOP, 2)))
    assert saved.count == len(commands) and saved.maximum_ctrl_error <= 1e-8

    sensor = load(EXP / "v2551_vertical_common_full_stop_departure/audit.py", "continued_native_sensor_audit")
    sensor.check_sensor_prefix(packets, setup["actor"], setup, trace, state, worker.frozen.exact)
    origin, predicted, tube, minimum = certificate
    assert origin == PRIOR_END and origin + len(predicted) - 1 == len(commands)
    assert observation["time"] == trace["time"][origin - 1]
    lower, upper = (tube[name][:, 0] for name in ("lo", "hi"))
    truth = worker.frozen.exact.actor_at(setup["actor"], trace["time"][origin - 1:])
    gap = float(max(0., np.maximum(lower - truth, truth - upper).max()))
    assert gap <= 1e-7
    shared = worker.committed.shared
    actual = shared.poses(trace["qpos"][origin:])
    difference = actual[:, 2] - predicted[1:, 2]
    error = np.linalg.norm(actual[:, :2] - predicted[1:, :2], axis=1) + (
        np.hypot(.44, .375) * abs(np.arctan2(np.sin(difference), np.cos(difference))))
    if move:
        import policy
        field = policy.Gate(setup).footprint
        static = policy.pose_values(field, predicted) - shared.GEOMETRY_PADDING
        actor = policy.motion_tracker.paired_rectangle_clearance(
            field, predicted, (lower + upper) / 2, (upper - lower) / 2) - shared.PADDING
        bound = np.minimum(static, actor)
        assert abs(float(bound.min()) - minimum) <= 1e-10 and minimum >= worker.scoped.FLOOR
        reserve = float((bound[1:] - .15 - error).min())
    else:
        reserve = minimum - .15 - float(error.max())
    assert reserve >= 0., (label, reserve)
    driver.pilot.write(drive / "CAUSAL_AUDIT.json", {
        "passed": True, "physical_steps": len(commands), "matched_prefix_native": origin,
        "continuation_physical_reserve_m": reserve,
        "minimum_physical_reserve_m": min(reserve, inherited["minimum_physical_reserve_m"]),
        "maximum_actor_coverage_gap_m": max(gap, inherited["maximum_actor_coverage_gap_m"]),
        "actuator_reconstruction_error": saved.maximum_ctrl_error, "verified_sensor_packets": len(packets)})
    driver.pilot.write(drive / "TRAJECTORY_AUDIT.json", {
        "passed": True, "physical_steps": len(commands), "full_stop_native": STOP, "verified_motion_native": move})


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
