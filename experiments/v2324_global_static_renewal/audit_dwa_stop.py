"""Reproduce the existing DWA safety stop without any new navigation commands."""
import argparse
import fcntl
import gzip
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2324_global_static_renewal"
DWA = ROOT / "runs/v2323_global_static_pair/west_east_full/DWA/drive"
sys.path.insert(0, str(ROOT / "experiments/v858_nav2_verified"))
from vehicle import GeometryCatalog, SelfGeometry, containment_margin, mj, pose_values


def read(path):
    return json.loads(path.read_text())


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    assert os.sched_getaffinity(0) == {2}
    raw = DWA / "vehicle"
    setup = read(raw / "SETUP.json")
    terminal = read(DWA / "FAILURE.json")
    assert not setup["dynamic"] and terminal["error"] == "NATIVE_SAFETY_ANOMALY"
    with gzip.open(raw / "CONTACTS.json.gz", "rt") as stream:
        contacts = json.load(stream)
    names = ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat")
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        model = mj.MjModel.from_binary_path(str(raw / "scene_model.mjb"))
        data = mj.MjData(model)
        with np.load(raw / "INITIAL_STATE.npz", allow_pickle=False) as saved:
            mj.mj_setState(model, data, saved["state"], mj.mjtState.mjSTATE_INTEGRATION)
        mj.mj_forward(model, data)
        catalog = GeometryCatalog(model, mj, raw / "PATCHED_ASSEMBLY.xml")
        with np.load(raw / "NATIVE_TRACE.npz", allow_pickle=False) as saved, np.load(
            raw / "FAILED_NATIVE_STATE.npz", allow_pickle=False,
        ) as failed:
            states = {name: np.concatenate((saved[name], failed[name][None, ...])) for name in names}
            expected_time = np.r_[saved["time"], float(failed["time"])]
            assert len(expected_time) == terminal["actual_native"] == len(contacts) - 1
            assert terminal["recorded_native"] == len(expected_time) - 1
        maximum = 0.0
        mismatches = 0
        for tick, expected in enumerate(expected_time, 1):
            index = tick - 1
            data.ctrl[:] = states["ctrl"][index]
            mj.mj_step(model, data)
            mj.mj_kinematics(model, data)
            mj.mj_collision(model, data)
            maximum = max(maximum, abs(data.time - expected), *(float(np.max(
                np.abs(getattr(data, name) - states[name][index]), initial=0)) for name in names))
            rows = [catalog.classify(c, tick, tick//8, data.time) for c in data.contact]
            actual = [(r["geom1_id"], r["geom2_id"], r["contact_type"], r["contact_distance"]) for r in rows]
            prior = contacts[tick]
            mismatches += len(actual) != len(prior) or any(
                a[:3] != tuple(b[:3]) or abs(a[3] - b[3]) > 1e-8 for a, b in zip(actual, prior))
        box = SelfGeometry(model, mj).actual(model, data)
        known = setup["known"]
        field = SimpleNamespace(
            half=(box[2:] - box[:2])/2, center_local=(box[2:] + box[:2])/2,
            rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
            sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
        q = data.qpos
        yaw = math.atan2(2*(q[3]*q[6]+q[4]*q[5]), 1-2*(q[5]**2+q[6]**2))
        clearance = float(pose_values(field, [[q[0], q[1], yaw]])[0])
        self_margin = float(containment_margin(box, [-.44, -.375, .44, .375]))
    assert maximum <= 1e-8 and mismatches == 0
    assert clearance < .15 - 1e-8 and self_margin >= -1e-10
    assert all(row[2] == "ground_support" for row in contacts[-1])
    result = {
        "passed": True, "actual_native_original": len(expected_time), "replayed_native": len(expected_time),
        "new_physical_navigation_steps": 0, "maximum_numeric_error": maximum,
        "contact_mismatch_ticks": mismatches,
        "failed_native_clearance_m": clearance, "failed_native_self_margin_m": self_margin,
        "failed_native_x_m": float(q[0]), "failed_native_y_m": float(q[1]),
        "failed_native_yaw_rad": yaw,
        "failed_step_bad_contacts": 0, "complete_original_stop_tail": False,
    }
    with (OUT / "DWA_SAFETY_STOP_REPLAY.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
