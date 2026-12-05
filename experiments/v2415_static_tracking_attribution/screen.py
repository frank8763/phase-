"""Trace the static route outcomes to actual vehicle pose and recorded certificates."""
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import os
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / "v2415_static_tracking_attribution"
PARENT = RUNS / "v2411_static_tracking_reserve_trial"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path):
    return json.loads(path.read_text())


def exact_equality(ref, guided):
    names = ("NATIVE_TRACE.npz", "INITIAL_STATE.npz")
    arrays = {}
    for file in names:
        with np.load(ref / file, allow_pickle=False) as left, np.load(guided / file, allow_pickle=False) as right:
            assert left.files == right.files
            arrays[file] = {name: np.array_equal(left[name], right[name]) for name in left.files}
    journals = [read(scope / "BODY_COMMANDS.json") for scope in (ref, guided)]
    controls = [tuple(tuple(row[1:]) for row in log) for log in journals]
    checks = {"native_arrays": arrays, "body_commands_equal": controls[0] == controls[1]}
    for channel in ("CONTACTS", "SENSORS"):
        with gzip.open(ref / f"{channel}.json.gz", "rb") as left, gzip.open(guided / f"{channel}.json.gz", "rb") as right:
            checks[channel.lower()+"_equal"] = json.loads(left.read()) == json.loads(right.read())
    return checks


def refusal(geometry, current, route, field, reference_poses, reference_arcs):
    records = [json.loads(line) for line in (current / "COMMON_GUARD.jsonl").read_text().splitlines()]
    row = records[-1]
    actual = np.asarray(row["origin"]["body"][:3])
    arc, planned = route.match(actual[None])
    planned = planned[0]
    idx = int(np.abs(reference_arcs-arc[0]).argmin())
    aligned = reference_poses[idx]
    error = actual-aligned
    error[2] = geometry.wrap(error[2])
    values = geometry.pose_values(field, np.array([actual, aligned, planned,
        np.r_[aligned[:2], actual[2]], np.r_[actual[:2], aligned[2]]]))
    best = max((min(item["motion_lower_m"], item["stop_2200_lower_m"]) for item in row["checks"]
                if item.get("legal_predicted_states_controls")), default=None)
    return {"native": row["origin"]["native_tick"], "reference_native": idx+1,
            "arc_m": float(arc[0]), "reference_arc_m": float(reference_arcs[idx]),
            "actual_pose": actual.tolist(), "reference_pose": aligned.tolist(),
            "guide_pose": planned.tolist(), "actual_minus_reference_xy_yaw": error.tolist(),
            "footprint_clearance_m": dict(zip(("actual", "matched_reference", "public_guide",
                "reference_center_actual_yaw", "actual_center_reference_yaw"), values.tolist(), strict=True)),
            "nominal_command": row["checks"][0]["request"],
            "best_recorded_legal_certificate_m": best, "all_recorded_trials_refused": not row["accepted"]}


def main():
    assert os.sched_getaffinity(0) == {4}
    bound = read(OUT / "INPUTS.json")
    for name, expect in bound.items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expect, name
    geometry = load(ROOT / "experiments/v2398_vertical_refusal_diagnostic/screen.py")
    definitions = read(PARENT / "TASKS.json")["tasks"]
    states = read(PARENT / "ASSIGNMENTS.json")
    outcomes = {}
    for key, state in states.items():
        if state["reference"] != "arrival":
            outcomes[key] = {"methods": state["candidates"], "reference_status": state["reference"]}
            continue
        drive = PARENT / key
        reference = drive / "REFERENCE/drive"
        known = read(reference / "vehicle/SETUP.json")["known"]
        field = SimpleNamespace(half=np.array([.44, .375]), center_local=np.zeros(2),
            rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
            sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
        terminal = read(reference / "RESULT.json")
        with np.load(reference / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as raw:
            ref_poses = geometry.pose(raw["qpos"][:terminal["normal_native"]])
        route = geometry.Route(definitions[key]["path"])
        ref_arcs, _ = route.match(ref_poses)
        records = {}
        for method, status in state["candidates"].items():
            lane = drive / method / "drive"
            row = {"status": status}
            if status in ("arrival", "safety_refusal", "other_nonarrival"):
                candidate = read(lane / "RESULT.json")
                row.update(actual_native=candidate["actual_native"], goal_distance_m=candidate["goal_distance_m"],
                           heading_error_rad=candidate["heading_error_rad"])
                if method == "RP-CCR-GUIDED":
                    row["comparison_with_reference"] = exact_equality(reference / "vehicle", lane / "vehicle")
                elif (lane / "COMMON_GUARD.jsonl").is_file():
                    last = refusal(geometry, lane, route, field, ref_poses, ref_arcs)
                    if status == "safety_refusal":
                        assert last["all_recorded_trials_refused"]
                    row["last_recorded_guard_root"] = last
            records[method] = row
        outcomes[key] = {"methods": records, "reference_status": state["reference"]}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"directions": outcomes, "new_physical_steps": 0, "new_formal_tasks": 0},
                   stream, allow_nan=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
