"""Run a real dynamic branch on the preverified visible crossing B."""
import argparse
import fcntl
import gzip
import importlib.util
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2331_dynamic_axis_ablation"
sys.path.insert(0, str(ROOT / "experiments/v2317_crossing_reacquire"))
from recovery import execute
from adaptive import load
from gates import GATES

base = load("overnight_causal_dynamic_entry", ROOT / "experiments/v2307_causal_crossing/run.py")


def read(path):
    return json.loads(path.read_text())


def preflight():
    saved = ROOT / "runs/v2318_reacquire_entry/visible_crossing_B/REFERENCE/drive"
    setup = read(saved / "vehicle/SETUP.json")
    first = json.loads((saved / "CAUSAL_DECISIONS.jsonl").read_text().splitlines()[0])
    with gzip.open(saved / "vehicle/SENSORS.json.gz", "rt") as stream:
        scan = json.load(stream)[0]
    rows = {}
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for name, gate_class in GATES.items():
            gate = gate_class(setup)
            gate.observe(scan)
            result, _ = gate.try_pulse(first["origin"], 0, gate.bundle())
            assert result["admitted"], name
            rows[name] = result
    (OUT / "PREFLIGHT.json").write_text(json.dumps({
        "passed": True, "new_physical_steps": 0, "same_actual_initial_scan": True, "arms": rows,
    }, indent=2) + "\n")


def main():
    assert os.sched_getaffinity(0) == {2}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight", "drive"))
    parser.add_argument("method", choices=tuple(GATES))
    args = parser.parse_args()
    if args.stage == "preflight":
        preflight()
        return
    base.HERE, base.OUT = HERE, OUT
    base.SCOPE = OUT / "visible_crossing_B" / args.method / "drive"
    base.Gate = GATES[args.method]

    def run(vehicle, gate, output, task):
        return execute(vehicle, gate, output, task, base.current_origin, base.PRIOR.drive.pilot.write)

    base.execute = run
    base.main()


if __name__ == "__main__":
    main()
