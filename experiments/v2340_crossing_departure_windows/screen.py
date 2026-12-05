"""Apply fixed departure shifts to the measured moving segment."""
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2340_crossing_departure_windows"
spec = importlib.util.spec_from_file_location("phase_fixed_pose_geometry",
    ROOT / "experiments/v2339_fixed_pose_crossing_clearance/screen.py")
geometry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(geometry)
GATES = (.15, .24353421020226934)
TAIL = 2200
WAIT = 2500
DEPARTURES = np.arange(0, WAIT+1, 25)


def window_minimum(distance, positions):
    block_length = TAIL + 1
    trailing = (-len(distance)) % block_length
    blocks = np.pad(distance, (0, trailing), constant_values=np.inf).reshape(-1, block_length)
    prefix = np.minimum.accumulate(blocks, axis=1).ravel()
    suffix = np.minimum.accumulate(blocks[:, ::-1], axis=1)[:, ::-1].ravel()
    return np.minimum(suffix[positions], prefix[positions+TAIL])


def sample(batch):
    scope = ROOT / "runs" / batch / "visible_crossing_B/REFERENCE/drive"
    final = json.loads((scope / "RESULT.json").read_text())
    assert final["normal_native"] - WAIT == 3320 and final["stop_native"] == TAIL
    with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        scope / "vehicle/INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        q = trace["qpos"][WAIT-1:final["normal_native"]-1]
        actor = np.r_[initial["state"][-7:-5][None, :], trace["mocap_pos"][:, 0, :2]]
    # The t=0 mocap belongs to the exact reset. Confirm continuity with the
    # first measured physical frame before including the zero-wait schedule.
    assert np.linalg.norm(actor[1]-actor[0]) < .0008, actor[:2]
    gap = np.empty((len(q), len(DEPARTURES)))
    for relative, pose in enumerate(q):
        distance = geometry.clearance(pose, actor)
        positions = relative+DEPARTURES
        assert positions[-1]+TAIL < len(actor)
        gap[relative] = window_minimum(distance, positions)-.002
        if relative % 500 == 0:
            for index in (0, len(DEPARTURES)-1):
                origin = positions[index]
                assert gap[relative, index] == distance[origin:origin+TAIL+1].min()-.002
    rows = []
    for i, delay in enumerate(DEPARTURES):
        values = gap[:, i]
        row = {"departure_s": float(delay * .01), "worst_gap_m": float(values.min()),
               "worst_path_offset_native": int(values.argmin())}
        for gate in GATES:
            low = np.flatnonzero(values < gate)
            row[str(gate)] = {"passing": not len(low), "first_failing_path_offset_native": int(low[0]) if len(low) else None,
                              "failing_path_positions": int(len(low))}
        rows.append(row)
    return {"departure_grid": rows, "best_on_grid": max(rows, key=lambda row: row["worst_gap_m"]),
            "passing_counts": {str(gate): sum(row[str(gate)]["passing"] for row in rows) for gate in GATES}}


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {4}
    output = {phase: sample(batch) for phase, batch in geometry.SCOPES.items()}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"new_physical_steps": 0, "shifted_fixed_pose_geometry": True, "reference": output},
                  stream, indent=2, allow_nan=False)
        stream.write("\n")
