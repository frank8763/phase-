"""Independently check the native brake prefix, complete tail and new ranges."""
import gzip
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return json.loads(path.read_text())


def read_gzip(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def audit(scope, reference, prediction):
    inputs = read(scope / "BRANCH_ROOT.json")
    tick = inputs["prefix_native"]
    assert inputs["exact_prefix"]
    m = read(scope / "vehicle/SETUP.json")
    known = m["known"]
    commands = read(scope / "vehicle/BODY_COMMANDS.json")
    parent_commands = read(reference / "vehicle/BODY_COMMANDS.json")
    assert len(commands) == tick + 2200
    assert all(a[1:] == b[1:] for a, b in zip(commands[:tick], parent_commands[:tick]))
    assert all(row[1:3] == [0.0, 0.0] and not row[5] for row in commands[tick:])
    contacts = read_gzip(scope / "vehicle/CONTACTS.json.gz")
    old_contacts = read_gzip(reference / "vehicle/CONTACTS.json.gz")
    assert len(contacts) == tick + 2201 and contacts[:tick+1] == old_contacts[:tick+1]
    fields = ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat", "time")
    with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as fresh, np.load(
        reference / "vehicle/NATIVE_TRACE.npz", allow_pickle=False
    ) as old, np.load(prediction, allow_pickle=False) as forecast:
        assert all(np.array_equal(fresh[name][:tick], old[name][:tick]) for name in fields)
        assert len(fresh["time"]) == tick + 2200
        assert float(np.min(fresh["clearance"])) >= .15 - 1e-8
        assert float(np.min(fresh["self_margin"])) >= -1e-10
        tail_clear = float(np.min(fresh["clearance"][tick:]))
        q = fresh["qpos"][tick-1:]
        vel = fresh["qvel"][tick-1:]
        yaw = np.arctan2(2 * (q[:, 3]*q[:, 6] + q[:, 4]*q[:, 5]),
                         1 - 2 * (q[:, 5]**2 + q[:, 6]**2))
        assert forecast["states"].shape == (2201, 8)
        assert forecast["ctrl"].shape == (2200, 4)
        ctrl_error = float(np.max(abs(forecast["ctrl"] - fresh["ctrl"][tick:, m["actuator_ids"]])))
        assert ctrl_error <= 1e-8
        predicted = forecast["states"]
        position_error = np.linalg.norm(q[:, :2] - predicted[:, :2], axis=1)
        yaw_delta = yaw - predicted[:, 2]
        heading_error = abs(np.arctan2(np.sin(yaw_delta), np.cos(yaw_delta)))
        envelope_error = float(np.max(position_error + math.hypot(.44, .375) * heading_error))
        speed = np.linalg.norm(vel[:, :2], axis=1)
        violations = np.flatnonzero((speed > .03) | (abs(vel[:, 5]) > .03))
        settled = int(violations[-1] + 1) if len(violations) else 0
        assert settled <= 2200 - 50
        park_speed = float(speed[-1])
        travel = float(np.linalg.norm(np.diff(q[:, :2], axis=0), axis=1).sum())
        max_position_error = float(position_error.max())
        max_heading_error = float(heading_error.max())

    spec = importlib.util.spec_from_file_location(
        "v2300_saved_range_input", ROOT / "experiments/v2300_crossing_observability/analyze.py")
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)
    from motion_tracker import capsule_constraints

    scans = read_gzip(scope / "vehicle/SENSORS.json.gz")
    assert [row["native_tick"] for row in scans] == list(range(0, tick+2200, 5))
    parent_scans = read_gzip(reference / "vehicle/SENSORS.json.gz")
    assert scans[:tick//5+1] == parent_scans[:tick//5+1]
    future = [scan for scan in scans if scan["native_tick"] > tick]
    positive = [scan["native_tick"] - tick for scan in future
                if capsule_constraints(scorer.measured_rays(scan), known["known_rectangles"],
                                       known["known_circles"])[2]]
    reserve = inputs["selection"]["geometry"]["full_lower_m"] - .15
    return {
        "passed": True, "formal_task": False, "exact_prefix_reproduced_native": tick,
        "actual_brake_native": 2200, "safe_tail": True, "actual_tail_minimum_clearance_m": tail_clear,
        "braking_travel_m": travel, "settled_after_native": settled, "final_speed_m_s": park_speed,
        "native_control_prediction_max_error": ctrl_error,
        "measured_prediction_position_max_error_m": max_position_error,
        "measured_prediction_heading_max_error_rad": max_heading_error,
        "measured_pose_envelope_error_m": envelope_error,
        "remaining_predicted_clearance_margin_m": reserve,
        "observed_prediction_error_inside_reserve": envelope_error <= reserve,
        "post_branch_scans": len(future), "post_branch_certified_foreground_frames": len(positive),
        "post_branch_first_certified_foreground_native": positive[0] if positive else None,
    }


if __name__ == "__main__":
    directory, reference, prediction = map(Path, sys.argv[1:])
    result = audit(directory, reference, prediction)
    with (directory / "BRAKE_AUDIT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
