"""Compare saved roots at matched arclength and run the production certificate."""
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2398_vertical_refusal_diagnostic"
PARENT = ROOT / "runs/v2396_vertical_static_dispatch"
KEY = "north_south_full_pose"
METHODS = ("RP-CCR-GUIDED", "RPP")
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
from exact_footprint import pose_values


def read(path):
    return json.loads(path.read_text())


def save(name, value):
    with (OUT / name).open("x") as stream:
        json.dump(value, stream, allow_nan=False, indent=2)
        stream.write("\n")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def drive(method):
    return PARENT / KEY / method / "drive"


def wrap(value):
    return np.arctan2(np.sin(value), np.cos(value))


def pose(qpos):
    w, x, y, z = qpos[:, 3:7].T
    heading = np.arctan2(2*(w*z+x*y), 1-2*(y*y+z*z))
    return np.column_stack((qpos[:, :2], heading))


def offset(heading):
    return .3 * np.stack((np.cos(heading), np.sin(heading)), axis=-1)


class Route:
    def __init__(self, path):
        self.path = np.asarray(path)
        self.dxy = np.diff(self.path[:, :2], axis=0)
        self.lengths = np.linalg.norm(self.dxy, axis=1)
        assert np.all(self.lengths > 0)
        self.arclengths = np.r_[0., np.cumsum(self.lengths)]

    def match(self, poses):
        rear = poses[:, :2] - offset(poses[:, 2])
        arcs, aligned = [], []
        for block in np.array_split(rear, max(1, math.ceil(len(rear)/128))):
            relative = block[:, None, :] - self.path[:-1, :2]
            along = np.clip((relative*self.dxy).sum(axis=2) / self.lengths**2, 0., 1.)
            error = relative - along[:, :, None]*self.dxy
            segments = (error**2).sum(axis=2).argmin(axis=1)
            fraction = along[np.arange(len(block)), segments]
            yaw = self.path[segments, 2] + fraction*wrap(self.path[segments+1, 2] - self.path[segments, 2])
            center = self.path[segments, :2] + fraction[:, None]*self.dxy[segments] + offset(yaw)
            arcs.extend(self.arclengths[segments] + fraction*self.lengths[segments])
            aligned.extend(np.column_stack((center, yaw)))
        return np.asarray(arcs), np.asarray(aligned)


def geometry():
    assert os.sched_getaffinity(0) == {4}
    with (OUT / "GEOMETRY.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    task = read(PARENT / "TASKS.json")["tasks"][KEY]
    route = Route(task["path"])
    ref = drive("REFERENCE")
    terminal = read(ref / "RESULT.json")
    assert terminal["development_pose_arrival"] and terminal["final_stop_complete"]
    known = read(ref / "vehicle/SETUP.json")["known"]
    field = SimpleNamespace(half=np.array([.44, .375]), center_local=np.zeros(2),
        rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
        sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    with np.load(ref / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as saved:
        reference_poses = pose(saved["qpos"][:terminal["normal_native"]])
    ref_arcs, _ = route.match(reference_poses)
    comparisons = {}
    for method in METHODS:
        current = drive(method)
        result = read(current / "RESULT.json")
        assert result["termination"] == "COMMON_STATIC_PREDICTION_AND_BRAKE_REFUSED"
        assert result["final_stop_complete"] and result["stop_native"] == 2200
        rows = [json.loads(line) for line in (current / "COMMON_GUARD.jsonl").read_text().splitlines()]
        origin = rows[-1]["origin"]
        ticks = (origin["native_tick"], result["actual_native"])
        assert ticks[0] == result["normal_native"]
        with np.load(current / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as saved:
            observed = pose(saved["qpos"][np.asarray(ticks)-1])
        assert np.allclose(observed[0], origin["body"][:3], rtol=0, atol=1e-12)
        arc, planned = route.match(observed)
        for i, kind in enumerate(("refusal", "settled")):
            reference_index = int(np.abs(ref_arcs - arc[i]).argmin())
            same_arc = reference_poses[reference_index]
            actual, plan = observed[i], planned[i]
            poses = {
                "actual": actual, "public_route": plan, "measured_reference": same_arc,
                "route_center_actual_yaw": np.r_[plan[:2], actual[2]],
                "actual_center_route_yaw": np.r_[actual[:2], plan[2]],
            }
            error = actual - plan
            error[2] = wrap(error[2])
            values = pose_values(field, np.array(list(poses.values())))
            comparisons[f"{method}/{kind}"] = {
                "candidate_tick": ticks[i], "reference_tick": reference_index+1,
                "arclength_m": float(arc[i]), "reference_arclength_m": float(ref_arcs[reference_index]),
                "candidate_minus_plan_xy_yaw": error.tolist(),
                "poses": {name: value.tolist() for name, value in poses.items()},
                "geometric_clearance_m": dict(zip(poses, values.tolist(), strict=True)),
            }
    save("GEOMETRY.json", {"rows": comparisons, "new_physical_steps": 0})


def qualify_witness(fixed, gate, packet, proof):
    speed, yaw = proof["request"]
    code, _, computed, initial = gate.trace(packet, speed, yaw, capture=True)
    assert code == 0 and len(computed) == 2205
    predictor = fixed.prediction.Predictor(gate.setup, initial, fixed.rpccr_pose.PARAMETERS)
    predictor.adapter = fixed.prediction.base.Metadata.make(fixed.production.Adapter, gate.setup)
    predictor.adapter.last = np.asarray(initial["last_ctrl"]).copy()
    predictor.adapter.integral = initial["integral"]
    expected = np.array([np.concatenate(predictor.step(speed if i < 5 else 0., yaw if i < 5 else 0.))
                         for i in range(len(computed))])
    error = float(np.max(np.abs(computed-expected)))
    assert error <= 1e-8
    return {"full_prediction_steps": len(computed), "state_ctrl_max_error": error}


def sweep(fixed, gate, packet):
    speeds = (.01, .03, .05, .08, .1)
    fractions = (-1., -.75, -.5, -.25, 0., .25, .5, .75, 1.)
    cells = [gate.prove(packet, speed, fraction*speed/1.32)
             for speed in speeds for fraction in fractions]
    legal = [cell for cell in cells if cell["legal_predicted_states_controls"]]
    best = max(legal, key=lambda cell: min(cell["motion_lower_m"], cell["stop_2200_lower_m"]), default=None)
    return {"cells": cells, "accepted_count": sum(cell["accepted"] for cell in cells), "best_legal": best,
            "witness": qualify_witness(fixed, gate, packet, best) if best else None}


def certificates():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        source = read(OUT / "INPUTS.json")
        for path, expected in source.items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == expected, path
        fixed = load(ROOT / "experiments/v2326_global_static_bound_allocator/run_fixed.py")
        fixed.OUT = PARENT
        observed = read(OUT / "GEOMETRY.json")["rows"]
        results = {}
        for label, row in observed.items():
            method, kind = label.split("/")
            current = drive(method)
            scope = current / "vehicle"
            setup, packet, _ = fixed.measured_entry(scope, row["candidate_tick"], None)
            gate = fixed.ProductionGate(setup)
            if kind == "refusal":
                terminal = json.loads((current / "COMMON_GUARD.jsonl").read_text().splitlines()[-1])
                packet = terminal["origin"]
                assert not terminal["accepted"]
                assert [gate.prove(packet, *item["request"]) for item in terminal["checks"]] == terminal["checks"]
            ref_setup, ref_packet, _ = fixed.measured_entry(drive("REFERENCE") / "vehicle", row["reference_tick"], None)
            assert np.allclose(packet["body"][:3], row["poses"]["actual"], rtol=0, atol=1e-12)
            assert np.allclose(ref_packet["body"][:3], row["poses"]["measured_reference"], rtol=0, atol=1e-12)
            results[label] = {"candidate": sweep(fixed, gate, packet),
                              "matched_reference": sweep(fixed, fixed.ProductionGate(ref_setup), ref_packet)}
        save("drive/RESULT.json", {"rows": results, "new_physical_steps": 0, "new_formal_tasks": 0})


if __name__ == "__main__":
    mode, = sys.argv[1:]
    {"geometry": geometry, "certificates": certificates}[mode]()
