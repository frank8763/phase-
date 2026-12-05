"""Read the earliest fixed-pose stop refuge on each actual reference trace."""
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2344_crossing_refuge_commitment"
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
from exact_footprint import pose_values

HALF = np.array([.44, .375])
TAIL = 2200
START = 2500
FLOORS = (.15, .24353421020226934)
REPORT_TICKS = (2500, 3500, 4000, 4500, 5000, 5500)
SOURCES = {"pi_over_2": "v2299_visible_crossing_reference", "three_pi_over_2": "v2332_dynamic_alternate_phase"}


def read(path):
    return json.loads(path.read_text())


def source(batch, fingerprint):
    scope = ROOT / "runs" / batch / "visible_crossing_B/REFERENCE/drive"
    path = scope / "vehicle/NATIVE_TRACE.npz"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == fingerprint
    setup = read(scope / "vehicle/SETUP.json")
    terminal = read(scope / "RESULT.json")
    assert terminal["development_pose_arrival"] and terminal["stop_native"] == TAIL
    return path, setup, terminal["normal_native"]


def future_minimum_actor(poses, actor, radius):
    # One row per stopping pose, with the measured actor from the same
    # native tick through the complete 22-second interval, inclusive.
    windows = np.lib.stride_tricks.sliding_window_view(actor, TAIL+1, axis=0).transpose(0, 2, 1)
    hold, instantaneous = np.empty(len(poses)), np.empty(len(poses))
    for index in range(0, len(poses), 128):
        part = slice(index, index+128)
        delta = windows[part] - poses[part, None, :2]
        yaw = poses[part, 2, None]
        c, s = np.cos(yaw), np.sin(yaw)
        actor_in_body = np.stack((delta[:, :, 0]*c+delta[:, :, 1]*s, -delta[:, :, 0]*s+delta[:, :, 1]*c), axis=2)
        outside = abs(actor_in_body)-HALF
        signed = np.linalg.norm(np.maximum(outside, 0), axis=2) + np.minimum(outside.max(axis=2), 0) - radius
        hold[part], instantaneous[part] = signed.min(axis=1), signed[:, 0]
    return hold, instantaneous


def earliest(hold, instantaneous, floor):
    next_stop = -1
    values = np.full(len(hold), -1, dtype=int)
    for i in range(len(hold)-1, -1, -1):
        if hold[i] >= floor:
            next_stop = i
        elif instantaneous[i] < floor:
            next_stop = -1
        values[i] = next_stop
    return values


def sample(batch, fingerprint):
    path, setup, normal = source(batch, fingerprint)
    known = setup["known"]
    field = SimpleNamespace(half=HALF, center_local=np.zeros(2), rectangles=np.asarray(known["known_rectangles"]),
                            circles=np.asarray(known["known_circles"]), sensor_points=[], sensor_extra=0.,
                            config=SimpleNamespace(lower=-5., upper=5.))
    with np.load(path, allow_pickle=False) as trace:
        q = trace["qpos"][START-1:normal]
        yaw = np.arctan2(2*(q[:, 3]*q[:, 6]+q[:, 4]*q[:, 5]), 1-2*(q[:, 5]**2+q[:, 6]**2))
        poses = np.column_stack((q[:, :2], yaw))
        actors = trace["mocap_pos"][START-1:normal+TAIL, 0, :2]
        assert len(actors) == len(poses)+TAIL
    static = pose_values(field, poses)
    held, moving = future_minimum_actor(poses, actors, setup["actor"]["radius_m"])
    hold = np.minimum(held, static) - .002
    instantaneous = np.minimum(moving, static) - .002
    results = {"source_trace_sha256": fingerprint, "native_start": START, "native_end": normal,
               "moving_path_minimum_geometry_m": float(instantaneous.min()), "gates": {}}
    for floor in FLOORS:
        found = earliest(hold, instantaneous, floor)
        duration = found - np.arange(len(found))
        assert all(hold[j] >= floor and instantaneous[i:j+1].min() >= floor
                   for i, j in enumerate(found) if j >= 0 and i % 31 == 0)
        max_at = int(np.argmax(duration))
        selected = []
        for tick in REPORT_TICKS:
            ix = tick-START
            j = found[ix]
            selected.append({"native_tick": tick, "x_m": float(poses[ix, 0]), "hold_clearance_m": float(hold[ix]),
                             "earliest_refuge_native": int(START+j) if j >= 0 else None,
                             "minimum_commitment_native": int(j-ix) if j >= 0 else None})
        results["gates"][str(floor)] = {"direct_stop_states": int(np.count_nonzero(duration == 0)),
            "continuation_required_states": int(np.count_nonzero(duration > 0)),
            "unreachable_states": int(np.count_nonzero(found < 0)), "max_commitment_native": int(duration[max_at]),
            "max_commitment_start_native": START+max_at, "refuge_native_by_origin":
            [int(j+START) if j >= 0 else None for j in found], "selected_checks": selected}
    return results


def main():
    assert os.sched_getaffinity(0) == {4}
    prior = read(ROOT / "runs/v2339_fixed_pose_crossing_clearance/drive/RESULT.json")["reference"]
    values = {phase: sample(name, prior[phase]["trace_sha256"]) for phase, name in SOURCES.items()}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"new_physical_steps": 0, "vehicle_dynamics_simulated": False,
                   "known_future_for_geometry_only": True, "reference": values}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
