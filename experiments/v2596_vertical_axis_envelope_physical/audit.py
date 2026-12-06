"""Independently reconstruct the causal authority and the complete measured brake."""
import math
from pathlib import Path
import sys

import numpy as np

from dispatch import BLOCK, EPISODES, EXP, HERE, PRIOR, STOP, load, scope_for


runner = load(HERE / "run.py", "axis_envelope_for_audit")


def main(drive, phase):
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    sensor = load(EXP / "v2551_vertical_common_full_stop_departure/audit.py", "axis_envelope_sensor_audit")
    refuge = runner.refuge_for(phase)
    modules = refuge.reference.modules()
    driver, dense, _, _ = modules
    task = runner.read(PRIOR / scope_for(phase) / "TASK.json")
    folder = drive / "vehicle"
    setup = runner.read(folder / "SETUP.json")
    vehicle, trace, state, packets, commands, contacts = runner.recorded_vehicle(folder, setup, dense)
    _, departure, _ = EPISODES[phase]
    native = departure + STOP
    q, v, clock = (trace[key] for key in ("qpos", "qvel", "time"))
    assert len(q) == len(commands) == native
    assert len(contacts) == native + 1
    assert all(c[1:3] == [0., 0.] and not c[5] for c in commands[-STOP:])
    assert [packet["native_tick"] for packet in packets] == list(range(0, native + 1, 5))
    assert trace["clearance"].min() >= .15 - 1e-8 and trace["self_margin"].min() >= -1e-10
    assert np.linalg.norm(v[-50:, :2], axis=1).max() <= .03 and abs(v[-50:, 5]).max() <= .03
    sensor.check_sensor_prefix(packets, setup["actor"], setup, trace, state, runner.exact)
    yaw = runner.committed.shared.poses(q)[:, 2]
    last = spans = 0
    max_gap, min_reserve = 0., float("inf")

    def coverage(lo, hi, stamp):
        truth = runner.exact.actor_at(setup["actor"], stamp + setup["dt"] * np.arange(len(lo)))
        return float(max(0., np.maximum(lo - truth[:, None], truth[:, None] - hi).max(axis=2).min(axis=1).max()))

    def authority(begin, end, certificate):
        nonlocal last, spans, max_gap, min_reserve
        origin, poses, tube, minimum = certificate
        assert begin == last and origin <= begin < end <= origin + len(poses) - 1
        stamp = float(clock[origin - 1]) if origin else float(state[0])
        gap = coverage(tube["lo"], tube["hi"], stamp)
        expected = poses[begin - origin + 1:end - origin + 1]
        delta = expected[:, 2] - yaw[begin:end]
        error = np.linalg.norm(q[begin:end, :2] - expected[:, :2], axis=1) + (
            math.hypot(.44, .375) * abs(np.arctan2(np.sin(delta), np.cos(delta))))
        reserve = minimum - .15 - float(error.max())
        assert gap <= 1e-7 and reserve >= 0, (begin, end, gap, reserve)
        last = end
        spans += 1
        max_gap = max(max_gap, gap)
        min_reserve = min(min_reserve, reserve)

    rebuilt = drive / "RECONSTRUCTED"
    rebuilt.mkdir()
    observation = runner.approach(vehicle, setup, task, modules, refuge, base, phase, rebuilt,
                                  lambda *args: runner.match_recorded(args[0], trace, contacts, *args[1:]), authority)
    for name in ("APPROACH_CERTIFICATES.jsonl", "REFUGE_CERTIFICATES.jsonl"):
        assert (rebuilt / name).read_bytes() == (drive / name).read_bytes(), name
    decision, certificate, bounds = runner.decision(vehicle, setup, modules, refuge, phase)
    assert {"observation": observation, **decision} == runner.read(drive / "DECISION.json")
    block_gap = None
    if bounds is not None:
        lo, hi = bounds
        assert len(lo) == BLOCK + STOP + 1
        block_gap = coverage(lo[:, None], hi[:, None], vehicle.sensor_rows[-1]["time"])
        assert block_gap <= 1e-7
    authority(departure, native, certificate)
    runner.committed.advance(vehicle, np.zeros((STOP, 2)))
    assert last == vehicle.count == native
    driver.pilot.write(drive / "CAUSAL_AUDIT.json", {
        "passed": True, "physical_steps": native, "authority_spans": spans, "minimum_physical_reserve_m": min_reserve,
        "maximum_actor_coverage_gap_m": max_gap, "candidate_actor_coverage_gap_m": block_gap,
        "verified_sensor_packets": len(packets), "actuator_reconstruction_error": vehicle.maximum_ctrl_error,
        "matched_prefix_native": departure})
    driver.pilot.write(drive / "TRAJECTORY_AUDIT.json", {
        "passed": True, "physical_steps": native, "full_stop_native": STOP,
        "independent_axis_decision": runner.expected_refusal(decision)})


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
