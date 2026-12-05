"""Check the saved causal stream, complete predicted reserves and realized actions."""
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

from policy import Gate, GEOMETRY, KERNEL, SPEED, TIMES, envelope, motion_tracker, pose_values, union_belief


def read(path):
    return json.loads(path.read_text())


def verify(scope):
    setup = read(scope / "vehicle/SETUP.json")
    actor = setup["actor"]
    assert actor["axis_xy"] == [0., 1.] and actor["maximum_speed_m_s"] <= .08
    assert actor["amplitude_m"] * actor["omega_rad_s"]**2 <= .005
    template = read(scope / "CAPABILITY_SUMMARY.json")
    normal = template["normal_native"]
    cmds = read(scope / "vehicle/BODY_COMMANDS.json")
    with gzip.open(scope / "vehicle/SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    rows = [json.loads(line) for line in (scope / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()]
    admitted = [row for row in rows if row["selected"] in ("FORWARD", "HOLD")]
    assert len(admitted) > 0 and len(admitted)*100 == normal
    assert [row["native_tick"] for row in admitted] == list(range(0, normal, 100))
    assert len(cmds) == normal+2200
    assert all(c[1:3] == [0, 0] and not c[5] for c in cmds[normal:])
    assert [scan["native_tick"] for scan in scans] == list(range(0, normal+2200, 5))
    if len(rows) > len(admitted):
        assert len(rows) == len(admitted)+1 and rows[-1]["selected"] == "TERMINAL_STOP"
        assert rows[-1]["native_tick"] == normal
        assert not rows[-1]["forward"]["admitted"] and not rows[-1]["hold"]["admitted"]
    gate = Gate(setup)
    position = 0
    maximum_error = 0.
    minimum_reserve = float("inf")
    coverage_violations = 0
    decision_count = 0
    with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as actual:
        time = actual["time"]
        q = actual["qpos"]
        qv = actual["qvel"]
        controls = actual["ctrl"][:, setup["actuator_ids"]]
        limits = np.asarray(setup["limits"])
        slew = np.asarray(setup["slew_per_second"]) * .01
        assert len(time) == len(cmds)
        assert float(actual["clearance"].min()) >= .15 - 1e-8
        assert float(actual["self_margin"].min()) >= -1e-10
        assert np.all(controls >= limits[:, 0]-1e-8) and np.all(controls <= limits[:, 1]+1e-8)
        assert np.all(abs(np.diff(np.vstack([np.zeros(4), controls]), axis=0)) <= slew + 1e-8)
        yaw = np.arctan2(2*(q[:, 3]*q[:, 6]+q[:, 4]*q[:, 5]), 1-2*(q[:, 5]**2+q[:, 6]**2))
        body = np.c_[q[:, :2], yaw]
        for row in admitted:
            native = row["native_tick"]
            while position <= native//5:
                gate.observe(scans[position])
                position += 1
            chosen = row["selected"].lower()
            receipt = row[chosen]
            assert receipt["admitted"] and receipt["velocity_and_actuator_domain"]
            assert receipt["tracked_at_s"] == row["time"] == scans[native//5]["time"]
            assert receipt["outer_state_cells"] == gate.estimate["outer_state_cells"]
            assert row["certified_until_native"] == native + 2300
            v = SPEED if chosen == "forward" else 0.
            assert all(c[1:3] == [v, 0.] and not c[5] for c in cmds[native:native+100])
            artifact = scope / receipt["prediction_path"]
            assert hashlib.sha256(artifact.read_bytes()).hexdigest() == receipt["prediction_sha256"]
            with np.load(artifact, allow_pickle=False) as saved:
                predicted = saved["states"]
                actuator_prediction = saved["ctrl"]
            assert predicted.shape == (2301, 8) and actuator_prediction.shape == (2300, 4)
            assert np.allclose(predicted[0], row["origin"]["state"], rtol=0., atol=1e-12)
            if native:
                assert np.max(np.abs(predicted[0, :3] - body[native-1])) <= 1e-8

            lo, hi = envelope(union_belief, gate.estimate, True)
            static = pose_values(gate.footprint, predicted[:, :3])
            dynamic = GEOMETRY.dynamic_lower(motion_tracker, gate.footprint, predicted[:, :3], lo, hi)
            bound = float(np.minimum(static, dynamic).min()) - .002
            assert bound >= KERNEL.REQUIRED
            assert abs(bound - receipt["minimum_raw_m"]) <= 1e-9
            # Scene truth is offline here. It does not enter the live gate.
            phase = actor["omega_rad_s"]*(row["time"]+TIMES) + actor["phase_rad"]
            truth = np.asarray(actor["anchor_xy"]) + (
                actor["amplitude_m"] * np.sin(phase))[:, None] * np.asarray(actor["axis_xy"])
            excess = float(np.max(np.min(np.max(np.maximum(lo-truth[:, None], truth[:, None]-hi), axis=2), axis=1)))
            coverage_violations += int(excess > 1e-7)
            end = normal+2200 if native == normal-100 else native+100
            intended = predicted[1:1+end-native, :3]
            pose = body[native:end]
            displacement = np.linalg.norm(pose[:, :2]-intended[:, :2], axis=1)
            angle = pose[:, 2]-intended[:, 2]
            error = float(np.max(displacement+math.hypot(.44, .375)*abs(
                np.arctan2(np.sin(angle), np.cos(angle)))))
            maximum_error = max(maximum_error, error)
            minimum_reserve = min(minimum_reserve, bound-.15-error)
            decision_count += 1
        final_parked = bool(np.linalg.norm(qv[-50:, :2], axis=1).max() <= .03
                            and abs(qv[-50:, 5]).max() <= .03)
    return {
        "passed": bool(coverage_violations == 0 and minimum_reserve >= 0 and final_parked),
        "formal_task": False, "independent_causal_tracker_reconstruction": True,
        "verified_decisions": decision_count,
        "causal_forward_blocks": sum(row["selected"] == "FORWARD" for row in admitted),
        "causal_hold_blocks": sum(row["selected"] == "HOLD" for row in admitted),
        "actual_sensor_frames": len(scans), "complete_tail_native": 2200,
        "maximum_pose_envelope_deviation_m": maximum_error,
        "minimum_realized_reserve_m": minimum_reserve,
        "actor_forecast_coverage_violating_decisions": coverage_violations,
        "parked": final_parked, "oracle_inputs_in_controller": False,
    }


if __name__ == "__main__":
    target = Path(sys.argv[1])
    result = verify(target)
    (target / "TRAJECTORY_AUDIT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    assert result["passed"]
