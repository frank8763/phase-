"""Audit exact approach identity and time-aligned authority of the new arm."""
import math
from pathlib import Path
import sys

import numpy as np

from dispatch import ARMS, EPISODES, EXP, FLOOR, HERE, PRIOR, STOP, load, scope_for


runner = load(HERE / "run.py", "physical_native_from_saved_tape")


def main(directory, label):
    phase, method = ARMS[label]
    prefix = runner.prefix
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    sensor = load(EXP / "v2551_vertical_common_full_stop_departure/audit.py")
    refuge = prefix.refuge_for(phase)
    modules = refuge.reference.modules()
    driver, dense, _, _ = modules
    task = runner.read(PRIOR / scope_for(phase) / "TASK.json")
    folder = directory / "vehicle"
    setup = runner.read(folder / "SETUP.json")
    vehicle, trace, state, packets, commands, contacts = prefix.recorded_vehicle(folder, setup, dense)
    q, v, clock = (trace[name] for name in ("qpos", "qvel", "time"))
    assert len(commands) == len(q) and len(contacts) == len(q) + 1
    assert [packet["native_tick"] for packet in packets] == list(range(0, len(q) + 1, 5))
    assert trace["clearance"].min() >= .15 - 1e-8 and trace["self_margin"].min() >= -1e-10
    assert np.linalg.norm(v[-50:, :2], axis=1).max() <= .03 and abs(v[-50:, 5]).max() <= .03
    sensor.check_sensor_prefix(packets, setup["actor"], setup, trace, state, runner.exact)
    yaw = runner.committed.shared.poses(q)[:, 2]
    last = spans = 0
    max_gap, min_reserve = 0., float("inf")
    import policy

    field = policy.Gate(setup).footprint

    def authority(begin, end, certificate, pointwise=False):
        nonlocal last, spans, max_gap, min_reserve
        origin, poses, tube, minimum = certificate
        assert begin == last and origin <= begin < end <= origin + len(poses) - 1
        lo, hi = tube["lo"], tube["hi"]
        stamp = float(clock[origin - 1]) if origin else float(state[0])
        truth = runner.exact.actor_at(setup["actor"], stamp + setup["dt"] * np.arange(len(lo)))
        gap = float(max(0., np.maximum(lo - truth[:, None], truth[:, None] - hi).max(axis=2).min(axis=1).max()))
        indices = slice(begin - origin + 1, end - origin + 1)
        expected = poses[indices]
        delta = expected[:, 2] - yaw[begin:end]
        error = np.linalg.norm(q[begin:end, :2] - expected[:, :2], axis=1) + (
            math.hypot(.44, .375) * abs(np.arctan2(np.sin(delta), np.cos(delta))))
        reserve = minimum - .15 - float(error.max())
        if pointwise:
            assert lo.shape == hi.shape == (len(poses), 1, 2)
            lower, upper = lo[:, 0], hi[:, 0]
            shared = runner.committed.shared
            static = policy.pose_values(field, poses) - shared.GEOMETRY_PADDING
            actor = policy.motion_tracker.paired_rectangle_clearance(
                field, poses, (lower + upper) / 2, (upper - lower) / 2) - shared.PADDING
            bound = np.minimum(static, actor)
            assert abs(float(bound.min()) - minimum) <= 1e-10 and minimum >= FLOOR
            reserve = float((bound[indices] - .15 - error).min())
        assert gap <= 1e-7 and reserve >= 0, (begin, end, gap, reserve)
        last = end
        spans += 1
        max_gap, min_reserve = max(max_gap, gap), min(min_reserve, reserve)

    def match(actual, anchor, count, check_contacts):
        prefix.match_recorded(actual, trace, contacts, anchor, count, check_contacts)

    rebuilt = directory / "RECONSTRUCTED"
    rebuilt.mkdir()
    observation = prefix.approach(vehicle, setup, task, modules, refuge, base, phase, rebuilt, match, authority)
    for name in ("APPROACH_CERTIFICATES.jsonl", "REFUGE_CERTIFICATES.jsonl"):
        assert (rebuilt / name).read_bytes() == (directory / name).read_bytes(), name
    saved_decision = runner.read(directory / "DECISION.json")
    query = saved_decision["query"]
    decision, certificate = runner.decision(vehicle, setup, modules, refuge, phase, method, query)
    assert {"observation": observation, "query": query, **decision} == saved_decision
    _, start, _ = EPISODES[phase]
    move = decision["advance_native"]
    assert start + move + STOP == len(q)
    if move:
        assert query["command"] == runner.expected_proposal(phase, method)["command"]
        assert all(row[1:3] == query["command"] and not row[5] for row in commands[start:start + move])
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[-STOP:])
    authority(start, len(q), certificate, pointwise=bool(move))
    if move:
        runner.committed.advance(vehicle, np.broadcast_to(query["command"], (move, 2)))
    runner.committed.advance(vehicle, np.zeros((STOP, 2)))
    assert last == vehicle.count == len(q)
    driver.pilot.write(directory / "CAUSAL_AUDIT.json", {
        "passed": True, "physical_steps": last, "matched_prefix_native": start, "authority_spans": spans,
        "minimum_physical_reserve_m": min_reserve, "maximum_actor_coverage_gap_m": max_gap,
        "verified_sensor_packets": len(packets), "actuator_reconstruction_error": vehicle.maximum_ctrl_error})
    driver.pilot.write(directory / "TRAJECTORY_AUDIT.json", {
        "passed": True, "physical_steps": last, "full_stop_native": STOP, "verified_native_command": query["status"],
        "verified_motion_native": move})


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
