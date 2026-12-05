"""Independently reconstruct renewed decisions and inherited brake segments."""
import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np

from recovery import AdaptiveGate, HORIZON, HOLD, ROOT, SETTLED_WINDOW, SPEED, STOP, choose, settled
from adaptive import BASE, PRODUCTION, TIMES, load

ORIGINAL = load("v2315_audit_state", ROOT / "experiments/v2315_adaptive_crossing/audit.py")


def read(path):
    return json.loads(path.read_text())


def audit(scope):
    setup = read(scope / "vehicle/SETUP.json")
    actor = setup["actor"]
    assert setup["dynamic"] and actor["axis_xy"] == [0., 1.]
    assert actor["maximum_speed_m_s"] <= .08 and actor["amplitude_m"]*actor["omega_rad_s"]**2 <= .005
    summary = read(scope / "CAPABILITY_SUMMARY.json")
    assert summary["stop_native"] == STOP and not summary["bad_contacts"]
    normal = summary["normal_native"]
    cmds = read(scope / "vehicle/BODY_COMMANDS.json")
    rows = [json.loads(line) for line in (scope / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()]
    with gzip.open(scope / "vehicle/SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    assert rows and normal <= 8500 and len(cmds) == normal+STOP
    assert [scan["native_tick"] for scan in scans] == list(range(0, normal+STOP, 5))
    assert all(row[1:3] == [0., 0.] and not row[5] for row in cmds[normal:])
    gate = AdaptiveGate(setup)
    actuator = BASE.Metadata.make(PRODUCTION.Adapter, gate.setup)
    next_scan = next_command = native = 0
    recovery_start = None
    cert = None
    track_error = None
    coverage_failures = 0
    reserve_margin = float("inf")
    max_deviation = 0.
    durations = {"100": 0, "50": 0, "25": 0, "5": 0}
    counts = {"forward": 0, "hold": 0, "reserved_brake": 0}
    resumptions = []
    with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as actual, np.load(
        scope / "vehicle/INITIAL_STATE.npz", allow_pickle=False
    ) as stored_initial:
        q, v = actual["qpos"], actual["qvel"]
        raw = actual["ctrl"][:, setup["actuator_ids"]]
        yaw = np.arctan2(2*(q[:, 3]*q[:, 6]+q[:, 4]*q[:, 5]),
                         1-2*(q[:, 5]**2+q[:, 6]**2))
        poses = np.c_[q[:, :2], yaw]
        assert len(q) == len(v) == len(raw) == normal+STOP
        assert float(actual["clearance"].min()) >= .15 - 1e-8 and float(actual["self_margin"].min()) >= -1e-10

        def compare(plan, start, stop):
            start_offset = start-plan["origin"]
            stop_offset = stop-plan["origin"]
            assert 0 <= start_offset < stop_offset <= HORIZON
            actual_pose = poses[start:stop]
            predicted = plan["states"][start_offset+1:stop_offset+1, :3]
            angle = actual_pose[:, 2]-predicted[:, 2]
            error = float(np.max(np.linalg.norm(actual_pose[:, :2]-predicted[:, :2], axis=1)
                                + math.hypot(.44, .375)*abs(np.arctan2(np.sin(angle), np.cos(angle)))))
            return error, plan["lower_m"] - .15 - error

        for row in rows:
            assert row["native_tick"] == native and row["recovery_origin_before"] == recovery_start
            while next_command < native:
                generated = actuator.compute(*cmds[next_command][1:])
                assert np.max(abs(generated-raw[next_command])) <= 1e-8
                next_command += 1
            if native:
                q0, v0 = q[native-1], v[native-1]
            else:
                nq, nv = q.shape[1], v.shape[1]
                q0 = stored_initial["state"][1:1+nq]
                v0 = stored_initial["state"][1+nq:1+nq+nv]
            expected_origin = ORIGINAL.physical_origin(q0, v0, actuator)
            for key in ("state", "last_ctrl", "integral"):
                assert np.allclose(row["origin"][key], expected_origin[key], rtol=0., atol=1e-8), (native, key)
            while next_scan <= native//5:
                if track_error is None:
                    try:
                        gate.observe(scans[next_scan])
                    except (AssertionError, ValueError, RuntimeError) as exc:
                        track_error = f"{type(exc).__name__}: {exc}"
                next_scan += 1
            parked = recovery_start is not None and native-recovery_start >= SETTLED_WINDOW and settled(
                v[native-SETTLED_WINDOW:native])
            assert row["measured_settled"] == parked
            header = forecast = None
            candidate = None
            steps = 0
            attempts = []
            hold = None
            error = track_error
            states = None
            if error is None and (recovery_start is None or parked):
                try:
                    forecast = gate.bundle()
                    if forecast is not None:
                        header = {key: forecast[key] for key in (
                            "outer_cells_sha256", "tracked_at_s", "track_age_s")}
                    candidate, steps, attempts, hold, states = choose(
                        gate, row["origin"], forecast, 8500-native, cert is None or recovery_start is not None)
                except (AssertionError, ValueError, RuntimeError) as exc:
                    error = f"{type(exc).__name__}: {exc}"
            if error is not None:
                candidate, steps, attempts, hold = None, 0, [], None
            assert (row["proposal"], row["proposed_native"], row["attempts"], row["hold"],
                    row["qualification_error"], row["forecast"]) == (
                candidate, steps, attempts, hold, error, header), native

            if candidate == "FORWARD" or (recovery_start is None and candidate == "HOLD"):
                if recovery_start is not None:
                    assert hold["admitted"] and parked
                    resumptions.append({"native_tick": native, "brake_origin_native": recovery_start,
                                        "braking_elapsed_native": native-recovery_start,
                                        "forward_native": steps,
                                        "forward_lower_m": attempts[-1]["minimum_raw_m"],
                                        "hold_lower_m": hold["minimum_raw_m"]})
                selected, size = candidate, steps
                bound = attempts[-1] if selected == "FORWARD" else hold
                assert bound["admitted"] and bound["minimum_raw_m"] >= bound["required_raw_m"]
                assert states.shape == (HORIZON+1, 8) and HORIZON >= size+STOP
                assert row["time"] == scans[native//5]["time"] == header["tracked_at_s"]
                cert = {"origin": native, "states": states, "lower_m": bound["minimum_raw_m"]}
                phase = actor["omega_rad_s"]*(row["time"]+TIMES) + actor["phase_rad"]
                truth = np.asarray(actor["anchor_xy"]) + (
                    actor["amplitude_m"] * np.sin(phase))[:, None] * np.asarray(actor["axis_xy"])
                lo, hi = forecast["lo"], forecast["hi"]
                excess = float(np.max(np.min(np.max(np.maximum(lo-truth[:, None], truth[:, None]-hi), axis=2), axis=1)))
                coverage_failures += int(excess > 1e-7)
                recovery_start = None
                if selected == "FORWARD":
                    durations[str(size)] += 1
            else:
                assert cert is not None
                if recovery_start is None:
                    recovery_start = native
                    assert cert["origin"]+HORIZON >= recovery_start+STOP
                selected, size = "RESERVED_BRAKE", min(HOLD, 8500-native, recovery_start+STOP-native)
            assert size > 0 and selected == row["selected"] and size == row["applied_native"]
            assert row["recovery_origin_after"] == recovery_start and row["certificate_origin_native"] == cert["origin"]
            assert row["certified_until_native"] == cert["origin"] + HORIZON
            request = SPEED if selected == "FORWARD" else 0.
            assert all(cmd[1:3] == [request, 0.] and not cmd[5] for cmd in cmds[native:native+size])
            error, slack = compare(cert, native, native+size)
            max_deviation = max(max_deviation, error)
            reserve_margin = min(reserve_margin, slack)
            counts[selected.lower()] += 1
            native += size

        assert cert is not None
        assert normal == (native if recovery_start is None else recovery_start)
        if native < len(cmds):
            error, slack = compare(cert, native, len(cmds))
            max_deviation = max(max_deviation, error)
            reserve_margin = min(reserve_margin, slack)
        for index in range(next_command, len(cmds)):
            assert np.max(abs(actuator.compute(*cmds[index][1:])-raw[index])) <= 1e-8
        parked = settled(v[-SETTLED_WINDOW:])
    return {
        "passed": bool(coverage_failures == 0 and reserve_margin >= 0 and parked),
        "formal_task": False, "online_causal_evidence_reconstructed": True,
        "all_prediction_hashes_reconstructed": True, "allocations_reconstructed": True,
        "actor_forecast_coverage_failures": coverage_failures, "false_oracle_source": False,
        "max_actual_pose_envelope_error_m": max_deviation, "minimum_realized_reserve_m": reserve_margin,
        "actual_sensor_frames": len(scans), "full_final_stop_native": STOP, "parked": parked,
        "counts": counts, "forward_blocks_by_duration": durations, "successful_resumptions": resumptions,
    }


if __name__ == "__main__":
    target = Path(sys.argv[1])
    result = audit(target)
    with (target / "TRAJECTORY_AUDIT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    assert result["passed"]
