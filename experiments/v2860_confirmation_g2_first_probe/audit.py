"""Independently rebuild every static packet and check the command tape."""

import gzip
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v733_early_low_translation_scan"),
                str(ROOT / "runtime/mk-mini/training/phase14_lidar_depth_nav/envs")]
from phase14_sensor_utils import get_lidar_features
from sensor_model import corrupt
from plant import packet


def read(path):
    return json.loads(path.read_bytes())


def main(drive):
    vehicle = drive / "vehicle"
    setup = read(vehicle / "SETUP.json")
    expected = read(ROOT / "experiments/v2852_confirmation_redesign/TASKS.json")["tasks"]
    task, = [row for row in expected if row["task_id"] == "D101_static"]
    sensor = {"seed": task["sensor_seed"], "call_offset": 0, "cadence_native_ticks": 5}
    assert setup["noise"] == sensor and setup["actor"] is None
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)
    commands = read(vehicle / "BODY_COMMANDS.json")
    assert [p["native_tick"] for p in packets] == list(range(0, len(commands) + 1, 5))
    assert len(commands) >= 4400
    assert all(row[1:3] == [0., 0.] for row in commands[:2200])
    assert all(row[1:3] == [0., 0.] for row in commands[-2200:])
    assert all(.005 <= row[1] <= .1 and abs(row[2]) <= row[1] / 1.32 + 1e-12
               for row in commands[2200:-2200])
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as tape:
        for idx, measured in enumerate(packets):
            tick = idx * 5
            if tick:
                q = tape["qpos"][tick - 1]
                yaw = math.atan2(2*(q[3]*q[6] + q[4]*q[5]), 1 - 2*(q[5]**2 + q[6]**2))
                body, now = (*q[:2], yaw), float(tape["time"][tick - 1])
            else:
                origin = read(drive / "PREFIX_PROOF.json")["origin"]
                assert origin["native_tick"] == 0 and origin["sim_time"] == 0.
                assert math.dist(origin["body"][:2], setup["case"]["start_xy"]) <= 1e-8
                body, now = origin["body"], 0.
            recreated = packet(sensor, setup["known"], tick, now, body, get_lidar_features, corrupt)
            assert measured == recreated, tick
    requested = read(drive / "DECISION_INPUT.json")
    assert requested["packet"] == packets[2200 // 5]
    assert set(requested["public"]) == {"known", "actuator_ids", "limits", "slew_per_second", "dt"}
    result = {"passed": True, "packets": len(packets), "independent_process": True,
              "sensor_indices_exact": True, "prefix_steps": 2200, "stop_steps": 2200}
    with (drive / "CAUSAL_PACKET_AUDIT.json").open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
