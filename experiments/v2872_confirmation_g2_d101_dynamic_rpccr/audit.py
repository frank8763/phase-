"""Independently match the saved causal tape and verify evaluator-only coverage."""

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
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2860_confirmation_g2_first_probe.plant import packet
from experiments.v2870_confirmation_g2_dynamic_inputs.public_support import public_support
from phase14_sensor_utils import get_lidar_features
from sensor_model import corrupt


def actor_xy(actor, clock):
    amplitude = actor["amplitude_m"] * math.sin(clock * actor["omega_rad_s"] + actor["phase_rad"])
    return [center + amplitude * axis for center, axis in zip(actor["anchor_xy"], actor["axis_xy"], strict=True)]


def audit(drive):
    vehicle = drive / "vehicle"
    setup = inputs.read(vehicle / "SETUP.json")
    layout_id = setup["case"]["layout_id"]
    design = inputs.DESIGN
    layout, = [row for row in inputs.read(design / "REGISTRATION.json")["layouts"] if row["layout_id"] == layout_id]
    task, = [row for row in inputs.read(design / "TASKS.json")["tasks"]
             if row["task_id"] == f"{layout_id}_dynamic_A"]
    binding = inputs.evaluator_inputs(layout, task, "")
    actor, sensor = binding["actor"], binding["sensor"]
    assert setup["known"] == layout["known"] and setup["noise"] == sensor
    assert all(setup["actor"][key] == value for key, value in actor.items())
    assert setup["actor"]["mocap_id"] == 0 and setup["dynamic"]
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    with gzip.open(vehicle / "CONTACTS.json.gz", "rt") as stream:
        contacts = json.load(stream)
    commands = inputs.read(vehicle / "BODY_COMMANDS.json")
    assert [item["native_tick"] for item in packets] == list(range(0, len(commands) + 1, 5))
    assert len(contacts) == len(commands) + 1 and len(commands) >= 4400
    assert all(row[1:3] == [0., 0.] for row in commands[:2200] + commands[-2200:])
    assert all(.005 <= row[1] <= .1 and abs(row[2]) <= row[1] / 1.32 + 1e-12
               for row in commands[2200:-2200])
    assert not any(row[5] for row in commands)
    root = inputs.read(drive / "PREFIX_PROOF.json")["origin"]
    assert root["native_tick"] == 0 and root["sim_time"] == 0.
    assert math.dist(root["body"][:2], layout["start_xy"]) <= 1e-8
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as tape:
        q, clocks = tape["qpos"], tape["time"]
        assert len(q) == len(clocks) == len(commands)
        assert float(tape["clearance"].min()) >= .15 and float(tape["self_margin"].min()) >= -1e-10
        np.testing.assert_allclose(clocks, np.arange(1, len(commands) + 1) * .01, atol=1e-8, rtol=0.)
        actual = np.asarray([actor_xy(actor, clock) for clock in clocks])
        np.testing.assert_array_equal(actual, tape["mocap_pos"][:, 0, :2])
        np.testing.assert_array_equal(tape["mocap_quat"][:, 0], np.tile([1., 0., 0., 0.], (len(q), 1)))
        for item in packets:
            tick = item["native_tick"]
            if tick:
                x, y, _, w, qx, qy, z = q[tick - 1, :7]
                yaw = math.atan2(2 * (w * z + qx * qy), 1 - 2 * (qy**2 + z**2))
                body, clock = (x, y, yaw), float(clocks[tick - 1])
            else:
                body, clock = root["body"], 0.
            known = dict(layout["known"], known_circles=[*layout["known"]["known_circles"],
                                                        [*actor_xy(actor, clock), actor["radius_m"]]])
            assert item == packet(sensor, known, tick, clock, body, get_lidar_features, corrupt), tick
        assert np.linalg.norm(tape["qvel"][-1, :2]) <= .003 and abs(tape["qvel"][-1, 5]) <= .003
    request = inputs.read(drive / "DECISION_INPUT.json")
    assert request["packet"] == packets[440]
    assert set(request["public"]) == {"known", "actuator_ids", "limits", "slew_per_second", "dt"}
    assert request["public"]["known"] == layout["known"] and set(request["task"]) == {"path", "goal_xy", "goal_yaw"}
    reply = inputs.read(drive / "DECISION.json")
    prior = public_support(layout["family"])
    slack = None
    if "actor_boxes" in reply:
        low, high = map(np.asarray, reply["actor_boxes"])
        truth = np.asarray([actor_xy(actor, packets[440]["time"] + tick * .01) for tick in range(len(low))])
        assert high.shape == low.shape == (4301, 2)
        slack = float(min(np.min(truth - low), np.min(high - truth)))
        assert slack >= -1e-7
        assert np.all(low >= np.asarray(prior["center_lo_xy"]) - 1e-12)
        assert np.all(high <= np.asarray(prior["center_hi_xy"]) + 1e-12)
    if reply["disposition"] == "candidate":
        candidate = reply["selected"]
        assert candidate["decision_root_sha256"] == hashlib.sha256(inputs.encode(request["origin"])).hexdigest()
        assert len(commands) == candidate["end_tick"] and len(commands[2200:-2200]) == candidate["motion_ticks"]
        assert [row[1:3] for row in commands[2200:-2200]] == candidate["commands"]
        assert candidate["proof"]["actor_lower_m"] >= .24353421020226934
    else:
        assert len(commands) == 4400
    result = {"passed": True, "packets": len(packets), "independent_process": True,
              "actor_clock_exact": True, "minimum_actor_forecast_coverage_slack_m": slack,
              "actor_truth_only_in_evaluator": True, "common_prefix_ticks": 2200,
              "complete_stop_ticks": 2200}
    with (drive / "CAUSAL_PACKET_AUDIT.json").open("xb") as stream:
        stream.write(inputs.encode(result))


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
