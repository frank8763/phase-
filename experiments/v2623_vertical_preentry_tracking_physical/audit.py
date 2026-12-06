"""Reconstruct every authorization from the recorded physical scans and states."""
from pathlib import Path
import sys

import numpy as np

from dispatch import EXP, HERE, PRIOR_END, ROOT_DRIVE, STOP, load


runner = load(HERE / "run.py", "phase_v2623_saved_tracking")


def main(drive):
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
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[-STOP:])
    assert [row["native_tick"] for row in packets] == list(range(0, len(commands) + 1, runner.SCAN_STRIDE))
    assert trace["clearance"].min() >= .15 - 1e-8 and trace["self_margin"].min() >= -1e-10
    assert np.linalg.norm(trace["qvel"][-50:, :2], axis=1).max() <= .03 and abs(trace["qvel"][-50:, 5]).max() <= .03

    runner.reproduce(saved, commands[:PRIOR_END])
    runner.worker.prefix.match_recorded(saved, trace, contacts, ROOT_DRIVE / "vehicle", PRIOR_END, True)
    sensor = load(EXP / "v2551_vertical_common_full_stop_departure/audit.py", "phase_v2623_sensor_audit")
    sensor.check_sensor_prefix(packets, setup["actor"], setup, trace, initial, runner.worker.exact)

    import policy

    field = policy.Gate(setup).footprint
    shared = runner.committed.shared
    actual = shared.poses(trace["qpos"])
    last = PRIOR_END
    spans = []

    def check(begin, end, certificate):
        nonlocal last
        origin, poses, tube, minimum = certificate
        assert last == begin and origin <= begin < end <= origin + len(poses) - 1
        assert minimum >= runner.common.physical.FLOOR
        lower, upper = (tube[name][:, 0] for name in ("lo", "hi"))
        truth = runner.worker.exact.actor_at(
            setup["actor"], trace["time"][origin - 1] + setup["dt"] * np.arange(len(lower)))
        gap = float(max(0., np.maximum(lower - truth, truth - upper).max()))
        static = policy.pose_values(field, poses) - shared.GEOMETRY_PADDING
        actor = policy.motion_tracker.paired_rectangle_clearance(
            field, poses, (lower + upper) / 2, (upper - lower) / 2) - shared.PADDING
        bound = np.minimum(static, actor)
        assert abs(float(bound.min()) - minimum) <= 1e-10
        part = slice(begin - origin + 1, end - origin + 1)
        expected = poses[part]
        observed = actual[begin:end]
        delta = observed[:, 2] - expected[:, 2]
        error = np.linalg.norm(observed[:, :2] - expected[:, :2], axis=1) + (
            np.hypot(.44, .375) * abs(np.arctan2(np.sin(delta), np.cos(delta))))
        reserve = float((bound[part] - .15 - error).min())
        assert gap <= 1e-7 and reserve >= 0., (begin, end, gap, reserve)
        spans.append({"begin_native": begin, "end_native": end, "reserve_m": reserve, "actor_coverage_gap_m": gap})
        last = end

    reconstructed = drive / "RECONSTRUCTED_TRACKING_BLOCKS.jsonl"
    outcome = runner.execute(saved, setup, modules, reconstructed, check)
    assert reconstructed.read_bytes() == (drive / "TRACKING_BLOCKS.jsonl").read_bytes()
    assert last == saved.count == len(commands) == PRIOR_END + outcome["motion_native"] + STOP
    assert saved.maximum_ctrl_error <= 1e-8
    driver.pilot.write(drive / "CAUSAL_AUDIT.json", {
        "passed": True, "physical_steps": last, "matched_prefix_native": PRIOR_END, "spans": spans,
        "new_segment_reserve_m": min(row["reserve_m"] for row in spans),
        "minimum_physical_reserve_m": min(previous["minimum_physical_reserve_m"],
                                          *(row["reserve_m"] for row in spans)),
        "maximum_actor_coverage_gap_m": max(previous["maximum_actor_coverage_gap_m"],
                                           *(row["actor_coverage_gap_m"] for row in spans)),
        "actuator_reconstruction_error": saved.maximum_ctrl_error, "verified_sensor_packets": len(packets)})
    driver.pilot.write(drive / "TRAJECTORY_AUDIT.json", {
        "passed": True, "physical_steps": last, "full_stop_native": STOP, "termination": outcome["termination"]})


if __name__ == "__main__":
    main(Path(sys.argv[1]))
