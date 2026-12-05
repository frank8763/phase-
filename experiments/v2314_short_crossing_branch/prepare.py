"""Freeze the exact admitted 50-step prediction before any physical start."""
import fcntl
import json
import os
import sys

import numpy as np

from settings import BRAKE, OUT, ROOT, read, sha

sys.path.insert(0, str(ROOT / "experiments/v2310_crossing_persistent_axis"))
from axis import PersistentGate
from policy import BASE, GEOMETRY, KERNEL, PRODUCTION, SCORER, envelope, motion_tracker, pose_values, predict, union_belief

CASE = "visible_crossing_B"


def main():
    assert os.sched_getaffinity(0) == {2}
    source = BRAKE / CASE / "REFERENCE/drive"
    closure = ROOT / "runs/phase-v2307-causal-crossing-b-20261205-transport/REMOTE_CLOSURE.json"
    assert read(closure)["verified_members"] == 51
    prior = read(ROOT / "runs/v2312_crossing_macro_screen/RESULT.json")
    selected = next(row for row in prior["results"] if row["forward_native"] == 50)
    assert selected["modes"]["with_x_history"]["admitted"]
    state = json.loads((source / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()[-1])
    assert state["native_tick"] == 1100 and state["selected"] == "TERMINAL_STOP"
    setup = read(source / "vehicle/SETUP.json")
    scans = SCORER.load_scans(source / "vehicle/SENSORS.json.gz")
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        gate = PersistentGate(setup)
        for scan in scans[:221]:
            gate.observe(scan)
        assert scan["native_tick"] == state["native_tick"]
        states, ctrl, legal = predict(KERNEL, lambda s: BASE.Metadata.make(PRODUCTION.Adapter, s),
                                      gate.setup, state["origin"], 50)
        static = pose_values(gate.footprint, states[:, :3])
        lo, hi = envelope(union_belief, gate.estimate, True)
        dynamic = GEOMETRY.dynamic_lower(motion_tracker, gate.footprint, states[:, :3], lo, hi)
        bound = float(min(static.min(), dynamic.min()) - .002)
        assert abs(bound-selected["modes"]["with_x_history"]["minimum_m"]) <= 1e-10
        assert legal and bound >= KERNEL.REQUIRED
        axis = read(ROOT / "runs/v2310_crossing_persistent_axis/PREFLIGHT.json")
        assert axis["checks"]["1100"]["full_forecast_truth_excess_m"] <= 1e-7
        prediction = OUT / f"{CASE}_RESUME_PREDICTION.npz"
        assert not prediction.exists()
        np.savez_compressed(prediction, states=states, ctrl=ctrl)
        inputs = [closure] + [source / name for name in (
            "RESULT.json", "TRAJECTORY_AUDIT.json", "REPLAY.json", "CAUSAL_DECISIONS.jsonl",
            "vehicle/SETUP.json", "vehicle/INITIAL_STATE.npz", "vehicle/NATIVE_TRACE.npz",
            "vehicle/CONTACTS.json.gz", "vehicle/BODY_COMMANDS.json", "vehicle/SENSORS.json.gz",
        )]
        row = {"case": CASE, "selected": {
            "native_tick": state["native_tick"], "latest_measured_scan_time": scan["time"],
            "physical_admission": True, "prediction_sha256": sha(prediction),
            "hypotheses": {"RESUME": {"transverse": {"lower_m": bound}}}},
            "input_sha256": {str(path.relative_to(ROOT)): sha(path) for path in inputs}}
        with (OUT / "QUALIFY.json").open("x") as stream:
            json.dump({"physical_steps": 0, "courses": [row]}, stream, indent=2, allow_nan=False)
            stream.write("\n")


if __name__ == "__main__":
    main()
