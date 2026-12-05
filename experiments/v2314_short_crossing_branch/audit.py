"""Check the measured positive displacement and independent full-stop evidence."""
import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np


def read(path):
    return json.loads(path.read_text())


def unpack(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def main(scope, parent, prediction):
    origin = read(scope / "RESUME_ROOT.json")
    start = origin["native_tick"]
    setup = read(scope / "vehicle/SETUP.json")
    commands = read(scope / "vehicle/BODY_COMMANDS.json")
    assert len(commands) == start + 2250
    old = read(parent / "vehicle/BODY_COMMANDS.json")
    assert all(a[1:] == b[1:] for a, b in zip(commands[:start], old[:start]))
    assert all(row[1:3] == [.08, 0.] and not row[5] for row in commands[start:start+50])
    assert all(row[1:3] == [0., 0.] and not row[5] for row in commands[start+50:])
    contacts = unpack(scope / "vehicle/CONTACTS.json.gz")
    assert contacts[:start+1] == unpack(parent / "vehicle/CONTACTS.json.gz")[:start+1]
    scans = unpack(scope / "vehicle/SENSORS.json.gz")
    assert [item["native_tick"] for item in scans] == list(range(0, start+2250, 5))
    assert scans[:start//5+1] == unpack(parent / "vehicle/SENSORS.json.gz")[:start//5+1]
    with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as actual, np.load(
        parent / "vehicle/NATIVE_TRACE.npz", allow_pickle=False
    ) as old, np.load(prediction, allow_pickle=False) as forecast:
        for field in ("time", "qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat"):
            assert np.array_equal(actual[field][:start], old[field][:start])
        assert len(actual["time"]) == start+2250 and len(contacts) == start+2301
        q = actual["qpos"][start-1:]
        qv = actual["qvel"][start-1:]
        ctrl = actual["ctrl"][start-1:, setup["actuator_ids"]]
        limits = np.asarray(setup["limits"])
        rate = np.asarray(setup["slew_per_second"]) * .01
        assert np.all(ctrl >= limits[:, 0]-1e-8) and np.all(ctrl <= limits[:, 1]+1e-8)
        assert np.all(abs(np.diff(ctrl, axis=0)) <= rate + 1e-8)
        assert np.linalg.norm(qv[-50:, :2], axis=1).max() <= .03 and abs(qv[-50:, 5]).max() <= .03
        assert float(actual["self_margin"].min()) >= -1e-10
        clearance = float(actual["clearance"][start:].min())
        assert clearance >= .15-1e-8
        states = forecast["states"][:2251]
        assert states.shape == (2251, 8)
        yaw = np.arctan2(2*(q[:, 3]*q[:, 6]+q[:, 4]*q[:, 5]),
                         1-2*(q[:, 5]**2+q[:, 6]**2))
        offset = yaw - states[:, 2]
        error = np.linalg.norm(q[:, :2]-states[:, :2], axis=1)
        angle = abs(np.arctan2(np.sin(offset), np.cos(offset)))
        position_reserve_error = float((error + math.hypot(.44, .375)*angle).max())
        direction = [math.cos(yaw[0]), math.sin(yaw[0])]
        pulse_progress = float((q[50, :2]-q[0, :2]) @ direction)
        final_progress = float((q[-1, :2]-q[0, :2]) @ direction)
    with (scope / "RESUME_AUDIT.json").open("x") as stream:
        json.dump({
            "passed": True, "formal_task": False, "exact_prefix_reproduced_native": start,
            "forward_native": 50, "stop_native": 2200, "minimum_actual_new_clearance_m": clearance,
            "measured_pulse_progress_m": pulse_progress, "measured_progress_after_stop_m": final_progress,
            "forward_advance_pass": pulse_progress >= .03,
            "observed_position_reserve_error_m": position_reserve_error,
            "prediction_clearance_margin_m": origin["prediction_lower_m"]-.15,
            "observed_prediction_error_inside_reserve": position_reserve_error <= origin["prediction_lower_m"]-.15,
            "new_sensor_frames": len(scans)-start//5-1,
        }, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
