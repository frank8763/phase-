"""Independently regenerate the adaptive gate from actual saved inputs."""
import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np

from adaptive import AdaptiveGate, BASE, HORIZON, KERNEL, PRODUCTION, SPEED, STOP, TIMES, choose


def read(path):
    return json.loads(path.read_text())


def physical_origin(q, v, adapter):
    yaw = math.atan2(2*(q[3]*q[6] + q[4]*q[5]), 1-2*(q[5]**2+q[6]**2))
    c, s = math.cos(yaw), math.sin(yaw)
    forward = float(v[0]*c + v[1]*s)
    lateral = float(-v[0]*s + v[1]*c)
    result = KERNEL.initial({
        "body": [*q[:2], yaw, forward, float(v[5])],
        "steering": {"position": q[[7, 9]], "velocity": v[[6, 8]]},
        "controller_memory": {"last_ctrl": adapter.last.tolist(), "integral": adapter.integral},
    })
    result["state"][4] = lateral
    return result


def audit(scope):
    setup = read(scope / "vehicle/SETUP.json")
    assert setup["dynamic"]
    actor = setup["actor"]
    assert actor["axis_xy"] == [0., 1.] and actor["maximum_speed_m_s"] <= .08
    assert actor["amplitude_m"] * actor["omega_rad_s"]**2 <= .005
    summary = read(scope / "CAPABILITY_SUMMARY.json")
    assert summary["stop_native"] == STOP and not summary["bad_contacts"]
    normal = summary["normal_native"]
    cmds = read(scope / "vehicle/BODY_COMMANDS.json")
    rows = [json.loads(line) for line in (scope / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()]
    with gzip.open(scope / "vehicle/SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    assert [scan["native_tick"] for scan in scans] == list(range(0, normal+STOP, 5))
    assert len(cmds) == normal + STOP
    assert all(row[1:3] == [0., 0.] and not row[5] for row in cmds[normal:])
    assert rows and normal <= 8500

    gate = AdaptiveGate(setup)
    adapter = BASE.Metadata.make(PRODUCTION.Adapter, gate.setup)
    next_capture = 0
    next_state = 0
    native = 0
    forward_ticks = 0
    hold_ticks = 0
    coverage_violations = 0
    position_error = 0.
    reserve = float("inf")
    blocks = {"100": 0, "50": 0, "25": 0, "5": 0}
    distinct = {"forward": 0, "hold": 0, "terminal_stop": 0}
    with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as actual, np.load(
        scope / "vehicle/INITIAL_STATE.npz", allow_pickle=False
    ) as saved_initial:
        q = actual["qpos"]
        v = actual["qvel"]
        ctrl = actual["ctrl"][:, setup["actuator_ids"]]
        yaw = np.arctan2(2*(q[:, 3]*q[:, 6]+q[:, 4]*q[:, 5]),
                         1-2*(q[:, 5]**2+q[:, 6]**2))
        physical = np.c_[q[:, :2], yaw]
        assert len(q) == len(v) == len(ctrl) == len(cmds)
        assert float(actual["clearance"].min()) >= .15 - 1e-8
        assert float(actual["self_margin"].min()) >= -1e-10
        for row in rows:
            assert row["native_tick"] == native
            while next_state < native:
                cmd = cmds[next_state]
                calculated = adapter.compute(*cmd[1:])
                assert np.max(abs(calculated-ctrl[next_state])) <= 1e-8, next_state
                next_state += 1
            if native:
                q0, v0 = q[native-1], v[native-1]
            else:
                nq, nv = q.shape[1], v.shape[1]
                q0 = saved_initial["state"][1:1+nq]
                v0 = saved_initial["state"][1+nq:1+nq+nv]
            actual_origin = physical_origin(q0, v0, adapter)
            origin = row["origin"]
            for key in ("state", "last_ctrl", "integral"):
                assert np.allclose(actual_origin[key], origin[key], rtol=0, atol=1e-8), (native, key)
            error = None
            try:
                while next_capture <= native//5:
                    gate.observe(scans[next_capture])
                    next_capture += 1
                forecast = gate.bundle()
                action, length, tested, hold, states = choose(gate, origin, forecast, 8500-native, native == 0)
            except (AssertionError, ValueError, RuntimeError) as exc:
                error = f"{type(exc).__name__}: {exc}"
            if error is not None:
                assert row["qualification_error"] == error and row["selected"] == "TERMINAL_STOP"
                assert len(row["attempts"]) == 0 and row["applied_native"] == 0 and native == normal
                distinct["terminal_stop"] += 1
                break
            certificate = None if forecast is None else {
                name: forecast[name] for name in ("outer_cells_sha256", "tracked_at_s", "track_age_s")}
            assert row["forecast"] == certificate
            assert (action, length, tested, hold) == (
                row["selected"], row["applied_native"], row["attempts"], row["hold"]
            ), native
            if action == "TERMINAL_STOP":
                assert native == normal and length == 0
                distinct["terminal_stop"] += 1
                break
            assert row["qualification_error"] is None and action in ("FORWARD", "HOLD")
            assert length > 0 and native + length <= normal
            assert row["certified_until_native"] == native + HORIZON and HORIZON >= length + STOP
            assert row["time"] == scans[native//5]["time"] == certificate["tracked_at_s"]
            request = SPEED if action == "FORWARD" else 0.
            assert all(cmd[1:3] == [request, 0.] and not cmd[5] for cmd in cmds[native:native+length])
            if action == "FORWARD":
                forward_ticks += length
                blocks[str(length)] += 1
            else:
                hold_ticks += length
            distinct[action.lower()] += 1
            selected = tested[-1] if action == "FORWARD" else hold
            assert selected["admitted"] and selected["minimum_raw_m"] >= selected["required_raw_m"]
            assert states.shape == (HORIZON+1, 8)
            # Truth participates only here, after rebuilding the online certificate.
            phase = actor["omega_rad_s"]*(row["time"]+TIMES) + actor["phase_rad"]
            truth = np.asarray(actor["anchor_xy"]) + (
                actor["amplitude_m"]*np.sin(phase))[:, None]*np.asarray(actor["axis_xy"])
            lo, hi = forecast["lo"], forecast["hi"]
            violation = np.max(np.min(np.max(np.maximum(lo-truth[:, None], truth[:, None]-hi), axis=2), axis=1))
            coverage_violations += int(violation > 1e-7)
            executed = length + (STOP if native+length == normal else 0)
            target = states[1:executed+1, :3]
            measured = physical[native:native+executed]
            angle = target[:, 2]-measured[:, 2]
            error = float(np.max(np.linalg.norm(target[:, :2]-measured[:, :2], axis=1)
                                 + math.hypot(.44, .375)*abs(np.arctan2(np.sin(angle), np.cos(angle)))))
            position_error = max(position_error, error)
            reserve = min(reserve, selected["minimum_raw_m"]-.15-error)
            native += length
        assert native == normal and forward_ticks + hold_ticks == normal
        for actual_index in range(next_state, len(cmds)):
            assert np.max(abs(adapter.compute(*cmds[actual_index][1:])-ctrl[actual_index])) <= 1e-8
        parked = bool(np.linalg.norm(v[-50:, :2], axis=1).max() <= .03 and abs(v[-50:, 5]).max() <= .03)
    return {
        "passed": bool(coverage_violations == 0 and reserve >= 0 and parked),
        "formal_task": False, "track_measurements_reconstructed": True,
        "prediction_states_and_controls_hashes_reconstructed": True,
        "actuator_allocation_reconstructed": True,
        "causal_forward_native": forward_ticks, "causal_hold_native": hold_ticks,
        "causal_forward_blocks_by_duration": blocks, "decision_counts": distinct,
        "actual_sensor_frames": len(scans), "complete_tail_native": STOP, "parked": parked,
        "actor_forecast_coverage_violating_decisions": coverage_violations,
        "maximum_pose_envelope_deviation_m": position_error,
        "minimum_realized_reserve_m": reserve, "oracle_controls_used": False,
    }


if __name__ == "__main__":
    scope = Path(sys.argv[1])
    result = audit(scope)
    with (scope / "TRAJECTORY_AUDIT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    assert result["passed"]
