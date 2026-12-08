"""Independently audit the dynamic analysis boundary and authorized physical tape."""

import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe"),
                str(ROOT / "experiments/v733_early_low_translation_scan"),
                str(ROOT / "runtime/mk-mini/training/phase14_lidar_depth_nav/envs")]
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2855_confirmation_offline_runtime_adapters.budget import PREDICTION_FLOOR_M, STOP_TICKS
from experiments.v2855_confirmation_offline_runtime_adapters.tracking import AxisFrame, CausalTracker
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2860_confirmation_g2_first_probe.plant import packet
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.audit import actor_xy
from experiments.v2889_confirmation_g3_development_entry.audit import rows, yaw
from phase14_sensor_utils import get_lidar_features
from sensor_model import corrupt


def box_hash(value):
    return hashlib.sha256(np.ascontiguousarray(value, dtype="<f8").tobytes()).hexdigest()


def authority(events, commands, forecast):
    active = STOP_TICKS
    retained = 2 * STOP_TICKS
    regular, waits, calls = 0, 0, 0
    selections = {}
    start_count = 0
    standalone = {}
    for item in events:
        if item["kind"] == "worker_result":
            mode, result = item["mode"], item["result"]
            bounds = forecast(item["tick"], mode, result["forecast"])
            proofs = ([(r["proof"], r["motion_ticks"]) for r in result["certificates"]]
                      if mode == "candidate" else [(result["proof"], 0)])
            for proof, duration in proofs:
                length = proof["predicted_steps"] + 1
                assert proof["native"] == item["tick"]
                assert length == duration + STOP_TICKS + 1 or mode in ("prefix", "wait")
                assert proof["actor_box_low_sha256"] == box_hash(bounds[0][:length])
                assert proof["actor_box_high_sha256"] == box_hash(bounds[1][:length])
                if proof["admitted"]:
                    assert proof["static_lower_m"] >= PREDICTION_FLOOR_M
                    assert proof["actor_lower_m"] >= PREDICTION_FLOOR_M
                    assert proof["stopped"] and proof["legal"]
            if mode == "prefix":
                assert result["proof"]["admitted"] and result["proof"]["predicted_steps"] == 2 * STOP_TICKS
                start_count += 1
            elif mode == "candidate":
                calls += result["solver_calls"]
                if result["commands"] is not None:
                    selections[item["tick"]] = result["commands"], result["proof"]
            elif mode == "wait":
                standalone[item["tick"], "wait"] = result["proof"]
        elif item["kind"] == "standalone" and item["proof"]["admitted"]:
            assert item["tick"] == active and item["proof"]["predicted_steps"] == STOP_TICKS
            retained = active + STOP_TICKS
        elif item["kind"] in ("motion", "wait"):
            begin, end, proof = item["tick"], item["end_tick"], item["proof"]
            assert begin == active and proof["admitted"] and proof["predicted_steps"] == end - begin + STOP_TICKS
            actual = [row[1:3] for row in commands[begin:end]]
            if item["kind"] == "motion":
                expected, chosen = selections[begin]
                assert actual == expected and proof == chosen
                assert all(.005 <= v <= .1 and abs(w) <= v / 1.32 + 1e-12 for v, w in actual)
                regular += end - begin
            else:
                assert regular == 0 and end - begin == 500 and proof == standalone[begin, "wait"]
                assert all(row == [0., 0.] for row in actual)
                waits += 1
            active, retained = end, end + STOP_TICKS
    assert start_count == 1 and retained == len(commands) == active + STOP_TICKS
    assert regular <= 24000 and waits <= 4
    assert all(row[1:3] == [0., 0.] for row in commands[:STOP_TICKS] + commands[-STOP_TICKS:])
    return regular, waits, calls


def main(drive, anchor):
    path = drive / "vehicle"
    setup = inputs.read(path / "SETUP.json")
    task = inputs.read(drive / "PUBLIC_TASK.json")
    layout, = [row for row in inputs.read(inputs.DESIGN / "REGISTRATION.json")["layouts"]
               if row["layout_id"] == task["layout_id"]]
    row, = [row for row in inputs.read(inputs.DESIGN / "TASKS.json")["tasks"]
            if row["task_id"] == task["task_id"]]
    binding = inputs.evaluator_inputs(layout, row, "")
    actor, sensor = binding["actor"], binding["sensor"]
    assert setup["dynamic"] and setup["noise"] == sensor and setup["known"] == layout["known"]
    assert all(setup["actor"][key] == value for key, value in actor.items())
    scans = rows(path / "SENSORS.json.gz")
    contacts = rows(path / "CONTACTS.json.gz")
    commands = inputs.read(path / "BODY_COMMANDS.json")
    n = len(commands)
    assert len(contacts) == n + 1 and not any(row[5] for row in commands)
    bad = {"robot_obstacle_contact", "robot_obstacle_penetration", "unknown_contact", "robot_self_contact"}
    assert all(row[2] not in bad for group in contacts for row in group)
    assert [scan["native_tick"] for scan in scans] == list(range(0, n + 1, 5))
    with np.load(path / "INITIAL_STATE.npz", allow_pickle=False) as initial, np.load(
        path / "NATIVE_TRACE.npz", allow_pickle=False
    ) as trace:
        if anchor is not None:
            with np.load(anchor / "INITIAL_STATE.npz", allow_pickle=False) as other, np.load(
                anchor / "NATIVE_TRACE.npz", allow_pickle=False
            ) as other_trace:
                np.testing.assert_array_equal(initial["state"], other["state"])
                for name in trace.files:
                    np.testing.assert_array_equal(trace[name][:STOP_TICKS], other_trace[name][:STOP_TICKS])
            assert contacts[:STOP_TICKS + 1] == rows(anchor / "CONTACTS.json.gz")[:STOP_TICKS + 1]
            assert scans[:STOP_TICKS // 5 + 1] == rows(anchor / "SENSORS.json.gz")[:STOP_TICKS // 5 + 1]
        start, start_yaw = initial["state"][1:3], yaw(initial["state"][1:8])
        assert math.dist(start, layout["start_xy"]) <= 1e-8
        assert abs(math.remainder(start_yaw - layout["start_yaw"], math.tau)) <= 1e-8
        time = trace["time"]
        assert len(time) == n and float(trace["clearance"].min()) >= .15
        assert float(trace["self_margin"].min()) >= -1e-10
        np.testing.assert_allclose(time, np.arange(1, n + 1) * .01, atol=1e-8, rtol=0.)
        np.testing.assert_array_equal(trace["mocap_pos"][:, 0, :2], [actor_xy(actor, t) for t in time])
        for scan in scans:
            tick = scan["native_tick"]
            q = trace["qpos"][tick - 1] if tick else initial["state"][1:8]
            sim_time = float(time[tick - 1]) if tick else 0.
            known = dict(setup["known"], known_circles=[*setup["known"]["known_circles"],
                                                       [*actor_xy(actor, sim_time), actor["radius_m"]]])
            assert scan == packet(sensor, known, tick, sim_time, (*q[:2], yaw(q)), get_lidar_features, corrupt)
        final = trace["qpos"][-1]
        speed = float(np.linalg.norm(trace["qvel"][-1, :2]))

    runner, _, _, policy = entry.contracts()
    dense = runner.committed.reference.modules()[1]
    factory = dense.ref.GATES["RP-CCR-AXIS"]
    public = runner.worker.public_setup(setup)
    tracking = CausalTracker(factory, public, layout["family"])
    axis_only = task["method"] == "RP-CCR-AXIS"
    min_slack = math.inf
    seen = 0
    cached = {}

    def forecast(tick, mode, reported):
        nonlocal min_slack, seen
        if mode == "prefix":
            count = 2 * STOP_TICKS + 1
            name, bounds = "public_strip", AxisFrame(layout["family"]).support_box(count)
        elif tick in cached:
            name, bounds = cached[tick]
        else:
            requested = tick // 5 + 1
            assert requested >= seen
            for scan in scans[seen:requested]:
                tracking.observe(scan)
            seen = requested
            ages = np.arange(4301) * .01
            name, bounds = tracking.bounds(ages, runner.worker.periodic, policy.union_belief, axis_only=axis_only)
            cached[tick] = name, bounds
        assert name == reported
        lo, hi = bounds
        truth = np.asarray([actor_xy(actor, scans[tick // 5]["time"] + step * .01) for step in range(len(lo))])
        min_slack = min(min_slack, float(np.min(truth - lo)), float(np.min(hi - truth)))
        assert min_slack >= -1e-7
        return bounds

    events = [json.loads(line) for line in (drive / "DECISIONS.jsonl").read_bytes().splitlines()]
    terminal = events[-1]
    assert terminal["kind"] == "terminal" and terminal["vehicle_steps"] == n
    regular, waits, calls = authority(events, commands, forecast)
    assert terminal["motion_ticks"] == regular and terminal["waits"] == waits and terminal["decisions"] <= 24
    distance = math.dist(final[:2], task["goal_xy"])
    heading = abs(math.remainder(yaw(final) - task["goal_yaw"], math.tau))
    assert speed <= .03
    arrived = distance <= .45 and heading <= .15
    assert terminal["classification"] == "technical_censor" or (terminal["classification"] == "strict_arrival") == arrived
    with (drive / "CAUSAL_AUDIT.json").open("xb") as stream:
        stream.write(inputs.encode({"passed": True, "independent_process": True, "causal_packets": len(scans),
             "native_ticks": n, "complete_stop_ticks": STOP_TICKS, "matched_prefix_ticks": STOP_TICKS if anchor else None,
             "terminal_distance_m": distance, "terminal_heading_error_rad": heading, "terminal_speed_m_s": speed,
             "minimum_actor_forecast_coverage_slack_m": min_slack, "solver_calls": calls}))


