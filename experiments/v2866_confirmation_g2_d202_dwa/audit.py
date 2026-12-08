"""Regenerate and compare the D202 causal packets in a separate process."""

import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe"),
    str(ROOT / "experiments/v733_early_low_translation_scan"),
    str(ROOT / "runtime/mk-mini/training/phase14_lidar_depth_nav/envs"),
]
from phase14_sensor_utils import get_lidar_features
from sensor_model import corrupt
from plant import packet


def read(path):
    return json.loads(path.read_bytes())


def main(drive):
    vehicle = drive / "vehicle"
    setup = read(vehicle / "SETUP.json")
    design = ROOT / "experiments/v2852_confirmation_redesign"
    task, = [row for row in read(design / "TASKS.json")["tasks"] if row["task_id"] == "D202_static"]
    layout, = [row for row in read(design / "REGISTRATION.json")["layouts"] if row["layout_id"] == "D202"]
    sensor = {"seed": task["sensor_seed"], "call_offset": 0, "cadence_native_ticks": 5}
    assert setup["noise"] == sensor and setup["actor"] is None and setup["known"] == layout["known"]
    commands = read(vehicle / "BODY_COMMANDS.json")
    assert len(commands) >= 4400 and all(row[1:3] == [0., 0.] for row in commands[:2200] + commands[-2200:])
    assert all(.005 <= row[1] <= .1 and abs(row[2]) <= row[1] / 1.32 + 1e-12
               for row in commands[2200:-2200])
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    assert [row["native_tick"] for row in packets] == list(range(0, len(commands) + 1, 5))
    root = read(drive / "PREFIX_PROOF.json")["origin"]
    assert root["native_tick"] == 0 and math.dist(root["body"][:2], layout["start_xy"]) <= 1e-8
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as tape:
        for item in packets:
            tick = item["native_tick"]
            if tick:
                q = tape["qpos"][tick - 1]
                yaw = math.atan2(2*(q[3]*q[6] + q[4]*q[5]), 1 - 2*(q[5]**2 + q[6]**2))
                body, tm = (*q[:2], yaw), float(tape["time"][tick - 1])
            else:
                body, tm = root["body"], 0.
            assert item == packet(sensor, layout["known"], tick, tm, body, get_lidar_features, corrupt), tick
    assert read(drive / "DECISION_INPUT.json")["packet"] == packets[440]
    with (drive / "CAUSAL_PACKET_AUDIT.json").open("x") as stream:
        json.dump({"passed": True, "packets": len(packets), "independent_process": True,
                   "layout_id": "D202", "sensor_indices_exact": True}, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
