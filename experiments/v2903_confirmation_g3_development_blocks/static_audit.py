"""Independently verify the first formal D101 static tape and its authority."""

import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v733_early_low_translation_scan"),
                str(ROOT / "runtime/mk-mini/training/phase14_lidar_depth_nav/envs")]
from phase14_sensor_utils import get_lidar_features
from sensor_model import corrupt
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2855_confirmation_offline_runtime_adapters.budget import PREDICTION_FLOOR_M, STOP_TICKS
from experiments.v2860_confirmation_g2_first_probe.plant import packet

DURATIONS = (2100, 1600, 800, 400, 160, 80, 5)


def rows(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def yaw(state):
    w, x, y, z = state[3:7]
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def main(drive, anchor):
    vehicle = drive / "vehicle"
    setup = inputs.read(vehicle / "SETUP.json")
    assert setup["actor"] is None and not setup["dynamic"]
    task = inputs.read(drive / "PUBLIC_TASK.json")
    layout, = [row for row in inputs.read(inputs.DESIGN / "REGISTRATION.json")["layouts"]
               if row["layout_id"] == task["layout_id"]]
    assert task["task_id"] == f'{layout["layout_id"]}_static' and setup["known"] == layout["known"]
    commands = inputs.read(vehicle / "BODY_COMMANDS.json")
    scans = rows(vehicle / "SENSORS.json.gz")
    contacts = rows(vehicle / "CONTACTS.json.gz")
    decisions = [json.loads(line) for line in (drive / "DECISIONS.jsonl").read_bytes().splitlines()]
    tail = decisions[-1]
    n = len(commands)
    assert tail["kind"] == "terminal" and tail["vehicle_steps"] == n
    assert [scan["native_tick"] for scan in scans] == list(range(0, n + 1, 5))
    assert len(contacts) == n + 1
    assert all(row[1:3] == [0., 0.] for row in commands[:STOP_TICKS] + commands[-STOP_TICKS:])
    assert not any(row[5] for row in commands)
    bad = {"robot_obstacle_contact", "robot_obstacle_penetration", "unknown_contact", "robot_self_contact"}
    assert all(row[2] not in bad for contacts_at_tick in contacts for row in contacts_at_tick)
    with np.load(vehicle / "INITIAL_STATE.npz", allow_pickle=False) as initial, np.load(
        vehicle / "NATIVE_TRACE.npz", allow_pickle=False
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
        start = initial["state"][1:8]
        assert math.dist(start[:2], layout["start_xy"]) <= 1e-8
        assert abs(math.remainder(yaw(start) - layout["start_yaw"], math.tau)) <= 1e-8
        assert len(trace["time"]) == n
        assert np.allclose(trace["time"], np.arange(1, n + 1) * .01, atol=1e-8, rtol=0.)
        assert float(trace["clearance"].min()) >= .15 and float(trace["self_margin"].min()) >= -1e-10
        for scan in scans:
            tick = scan["native_tick"]
            q = trace["qpos"][tick - 1] if tick else start
            tm = float(trace["time"][tick - 1]) if tick else 0.
            assert scan == packet(setup["noise"], setup["known"], tick, tm, (*q[:2], yaw(q)),
                                  get_lidar_features, corrupt), tick
        roots = {}
        for row in decisions:
            if row["kind"] != "measured_root":
                continue
            root = row["origin"]
            tick = root["native_tick"]
            assert row["packet"] == scans[tick // 5]
            if tick:
                measured = trace["qpos"][tick - 1]
                velocity = trace["qvel"][tick - 1, :2].tolist()
                assert root["body"][:3] == [*measured[:2], yaw(measured)]
                roots[tick] = inputs.digest(inputs.encode({**root, "velocity": velocity}))
        terminal = trace["qpos"][-1]
        final_speed = float(np.linalg.norm(trace["qvel"][-1, :2]))
        assert final_speed <= .03
    assert hashlib.sha256((vehicle / "scene_model.mjb").read_bytes()).hexdigest() == setup["model_sha256"]
    outcomes = {row["tick"]: row["result"] for row in decisions
                if row["kind"] == "worker_result" and row["mode"] == "candidate"}
    start_proof, = [row["result"]["proof"] for row in decisions
                    if row["kind"] == "worker_result" and row["mode"] == "prefix"]
    assert start_proof["admitted"] and start_proof["predicted_steps"] == 2 * STOP_TICKS
    assert start_proof["static_lower_m"] >= PREDICTION_FLOOR_M
    tick = STOP_TICKS
    authority_end = 2 * STOP_TICKS
    for row in decisions:
        if row["kind"] == "standalone":
            assert row["tick"] == tick and row["root_sha256"] == roots[tick]
            proof = row["proof"]
            if proof["admitted"]:
                assert proof["native"] == tick and proof["predicted_steps"] == STOP_TICKS
                assert proof["static_lower_m"] >= PREDICTION_FLOOR_M
                authority_end = tick + STOP_TICKS
        if row["kind"] == "motion":
            assert row["tick"] == tick
            end = row["end_tick"]
            proof, candidate = row["proof"], outcomes[tick]
            assert end - tick in DURATIONS
            assert candidate["proof"] == proof and proof["admitted"] and proof["stopped"]
            assert proof["native"] == tick and proof["predicted_steps"] == end - tick + STOP_TICKS
            assert proof["static_lower_m"] >= PREDICTION_FLOOR_M
            assert [command[1:3] for command in commands[tick:end]] == candidate["commands"]
            assert all(.005 <= c[1] <= .1 and abs(c[2]) <= c[1] / 1.32 + 1e-12 for c in commands[tick:end])
            tick, authority_end = end, end + STOP_TICKS
    assert n == tick + STOP_TICKS == authority_end
    assert tail["motion_ticks"] == tick - STOP_TICKS and tail["waits"] == 0
    assert tail["motion_ticks"] <= 24000 and tail["decisions"] <= 24
    task = inputs.read(drive / "PUBLIC_TASK.json")
    goal_distance = math.dist(terminal[:2], task["goal_xy"])
    heading_error = abs(math.remainder(yaw(terminal) - task["goal_yaw"], math.tau))
    strict = goal_distance <= .45 and heading_error <= .15 and final_speed <= .03
    assert tail["classification"] == "technical_censor" or (tail["classification"] == "strict_arrival") == strict
    with (drive / "CAUSAL_AUDIT.json").open("xb") as stream:
        stream.write(inputs.encode({"passed": True, "native_ticks": n, "causal_packets": len(scans),
             "matched_prefix_ticks": STOP_TICKS if anchor else None, "complete_stop_ticks": STOP_TICKS,
             "terminal_distance_m": goal_distance, "terminal_heading_error_rad": heading_error,
             "terminal_speed_m_s": final_speed, "independent_process": True}))


