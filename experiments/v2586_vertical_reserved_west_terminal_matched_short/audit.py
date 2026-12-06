"""Reconstruct measured west controls, forecasts, and time-aligned authority."""
import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np

from dispatch import ANCHOR, ARMS, EXP, FLOOR, HERE, KEY, PRIOR, REFERENCE, STOP, WEST, load

runner = load(HERE / "run.py", "west_committed_actual_for_audit")
sensor = load(EXP / "v2551_vertical_common_full_stop_departure/audit.py", "west_committed_sensor_audit")


def main(drive, arm):
    assert arm in ARMS
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    saved = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    modules = runner.reference.modules()
    driver, dense, _, _ = modules
    task = base.read(PRIOR / KEY / "TASK.json")
    folder = drive / "vehicle"
    setup, commands = (base.read(folder / name) for name in ("SETUP.json", "BODY_COMMANDS.json"))
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
        folder / "INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        trace, state = dict(data), initial["state"]
    q, v, clock = (trace[key] for key in ("qpos", "qvel", "time"))
    assert len(commands) == len(q) and all(c[1:3] == [0., 0.] and not c[5] for c in commands[-STOP:])
    assert [packet["native_tick"] for packet in packets] == list(range(0, len(q) + 1, 5))
    assert trace["clearance"].min() >= .15 - 1e-8 and trace["self_margin"].min() >= -1e-10
    assert np.linalg.norm(v[-50:, :2], axis=1).max() <= .03 and abs(v[-50:, 5]).max() <= .03
    sensor.check_sensor_prefix(packets, setup["actor"], setup, trace, state, exact)
    vehicle = saved.SavedVehicle(trace, state, packets, commands, setup)
    vehicle.adapter = exact.exact_adapter(dense.ref, setup)
    import policy
    field = policy.Gate(setup).footprint
    yaw = runner.shared.poses(q)[:, 2]
    last = spans = 0
    max_gap, min_reserve = 0., float("inf")
    comparison = []

    def authority(begin, end, certificate, pointwise=False):
        nonlocal last, spans, max_gap, min_reserve
        origin, poses, tube, minimum = certificate
        assert begin == last and origin <= begin < end <= origin + len(poses) - 1
        lo, hi = (tube[name] for name in ("lo", "hi"))
        stamp = float(clock[origin - 1]) if origin else float(state[0])
        truth = exact.actor_at(setup["actor"], stamp + setup["dt"] * np.arange(len(lo)))
        gap = float(np.maximum(lo - truth[:, None], truth[:, None] - hi).max(axis=2).min(axis=1).max())
        portion = slice(begin - origin + 1, end - origin + 1)
        expected = poses[portion]
        delta = expected[:, 2] - yaw[begin:end]
        error = np.linalg.norm(q[begin:end, :2] - expected[:, :2], axis=1) + (
            math.hypot(.44, .375) * abs(np.arctan2(np.sin(delta), np.cos(delta))))
        reserve = scalar = minimum - .15 - float(error.max())
        if pointwise:
            assert lo.shape == hi.shape == (len(poses), 1, 2)
            lower, upper = lo[:, 0], hi[:, 0]
            static = policy.pose_values(field, poses) - runner.shared.GEOMETRY_PADDING
            dynamic = policy.motion_tracker.paired_rectangle_clearance(
                field, poses, (lower + upper) / 2, (upper - lower) / 2) - runner.shared.PADDING
            pointwise_floor = np.minimum(static, dynamic)
            assert abs(float(pointwise_floor.min()) - minimum) <= 1e-10 and minimum >= FLOOR
            matched = pointwise_floor[portion] - .15 - error
            reserve = float(matched.min())
            comparison.append({"begin": begin, "end": end, "matched_reserve_m": reserve,
                               "scalar_reserve_m": scalar, "worst_native": begin + int(np.argmin(matched)) + 1})
        assert gap <= 1e-7 and reserve >= 0, (begin, end, gap, reserve)
        last = end
        spans += 1
        max_gap, min_reserve = max(max_gap, gap), min(min_reserve, reserve)

    def match(actual, anchor, contacts):
        with np.load(anchor / "NATIVE_TRACE.npz", allow_pickle=False) as tape:
            assert all(np.array_equal(trace[key][:actual.count], tape[key][:actual.count]) for key in tape.files)
        with gzip.open(anchor / "SENSORS.json.gz", "rt") as stream:
            assert actual.sensor_rows == json.load(stream)[:actual.count // 5 + 1]
        if contacts:
            with gzip.open(anchor / "CONTACTS.json.gz", "rt") as original, gzip.open(
                folder / "CONTACTS.json.gz", "rt",
            ) as recorded:
                assert json.load(recorded)[:actual.count + 1] == json.load(original)[:actual.count + 1]

    reconstructed = drive / "RECONSTRUCTED"
    reconstructed.mkdir()
    result = runner.execute(vehicle, setup, task, modules, base, arm, reconstructed,
                            lambda actual: match(actual, WEST / KEY / "drive/vehicle", True),
                            lambda actual: match(actual, REFERENCE / KEY / "drive/vehicle", True),
                            lambda actual: match(actual, PRIOR / KEY / "REFERENCE/drive/vehicle", False), authority,
                            lambda actual: match(actual, ANCHOR / "long/drive/vehicle", True))
    for name in runner.LEDGERS:
        assert (reconstructed / name).read_bytes() == (drive / name).read_bytes(), name
    assert last == vehicle.count == len(q) == result["actual_native"]
    driver.pilot.write(drive / "NATIVE_RESERVES.json", comparison)
    driver.pilot.write(drive / "CAUSAL_AUDIT.json", {
        "passed": True, "physical_steps": last, "authority_spans": spans, "minimum_physical_reserve_m": min_reserve,
        "maximum_actor_coverage_gap_m": max_gap, "verified_sensor_packets": len(packets),
        "actuator_reconstruction_error": vehicle.maximum_ctrl_error, "west_prefix_exact": True,
    })
    driver.pilot.write(drive / "TRAJECTORY_AUDIT.json", {
        "passed": True, "full_stop_native": STOP, "physical_steps": last, "status": result["status"],
    })


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
