"""Execute the previously unused physical phase with a matched oracle reference."""
import argparse
import fcntl
import gzip
import importlib.util
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2332_dynamic_alternate_phase"
PRIOR = ROOT / "experiments/v2331_dynamic_axis_ablation"
KEY = "visible_crossing_B"
METHODS = ("REFERENCE", "AXIS-ABLATION", "RP-CCR-AXIS")
sys.path.insert(0, str(PRIOR))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path):
    return json.loads(path.read_text())


def qualify_oracle():
    pair = load("v2331_dynamic_core", PRIOR / "run_crossing.py")
    numerical = load("v2332_numerical_root", ROOT / "experiments/v2315_adaptive_crossing/audit.py")
    metadata = load("v2332_actual_metadata", ROOT / "experiments/v2315_adaptive_crossing/adaptive.py")
    scope = OUT / KEY / "REFERENCE/drive/vehicle"
    setup = read(scope / "SETUP.json")
    with gzip.open(scope / "SENSORS.json.gz", "rt") as stream:
        scan = json.load(stream)[0]
    with np.load(scope / "INITIAL_STATE.npz", allow_pickle=False) as state, np.load(
        scope / "NATIVE_TRACE.npz", allow_pickle=False,
    ) as trace:
        nq, nv = trace["qpos"].shape[1], trace["qvel"].shape[1]
        origin = numerical.physical_origin(
            state["state"][1:nq+1], state["state"][nq+1:nq+nv+1],
            metadata.BASE.Metadata.make(metadata.PRODUCTION.Adapter, setup))
    rows = {}
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for name, cls in pair.GATES.items():
            gate = cls(setup)
            gate.observe(scan)
            rows[name] = gate.try_pulse(origin, 0, gate.bundle())[0]
    verdict = all(row["admitted"] for row in rows.values())
    (OUT / "PREFLIGHT.json").write_text(json.dumps({
        "passed": verdict, "post_reference": True, "actual_initial_pair_from_reference": True,
        "new_physical_steps": 0, "arms": rows,
    }, indent=2) + "\n")


def main():
    assert os.sched_getaffinity(0) == {2}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight", "drive"))
    parser.add_argument("method", choices=METHODS)
    args = parser.parse_args()
    if args.stage == "preflight":
        qualify_oracle()
        return
    if args.method == "REFERENCE":
        original = load("v2332_preverified_oracle_runner",
                        ROOT / "experiments/v2299_visible_crossing_reference/run.py")
        original.OUT = OUT
        sys.argv[1:] = [KEY]
        original.main()
        return
    pair = load("v2332_causal_pair", PRIOR / "run_crossing.py")
    pair.OUT = OUT
    pair.HERE = Path(__file__).resolve().parent
    pair.base.TASKS = OUT / "TASKS.json"
    pair.base.SCORER.CROSSINGS = OUT
    binding = read(OUT / "PAIR_READBACK.json")
    for path, digest in binding["files"].items():
        assert pair.base.PRIOR.drive.pilot.sha(ROOT / path) == digest
    pair.main()


if __name__ == "__main__":
    main()
