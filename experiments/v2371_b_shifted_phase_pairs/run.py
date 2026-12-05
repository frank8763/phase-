"""Run a shifted B physical reference or an arm of the unchanged paired experiment."""
import importlib.util
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODULES = ROOT / "experiments"
BATCH = ROOT / "runs/v2371_b_shifted_phase_pairs"
COMPARISON = MODULES / "v2368_b_prospective_pair/compare.py"
KEY = "visible_crossing_B"
CONDITIONS = ("minus4", "plus4")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def paired(condition):
    assert condition in CONDITIONS
    pair = load("phase_v2371_pair", MODULES / "v2357_crossing_a_paired_commitment/run.py")
    out = BATCH / condition
    pair.HERE, pair.OUT, pair.PARENT = HERE, out, out
    pair.REFERENCE = out / KEY / "REFERENCE/drive"
    pair.KEY = KEY
    return pair


def main():
    assert os.sched_getaffinity(0) == {2}
    condition, phase = sys.argv[1:]
    assert condition in CONDITIONS
    out = BATCH / condition
    if phase == "reference":
        oracle = load("phase_v2371_oracle", MODULES / "v2299_visible_crossing_reference/run.py")
        oracle.OUT = out
        sys.argv[1:] = [KEY]
        oracle.main()
        return
    pair = paired(condition)
    source = pair.ref.read(out / "SOURCE_READBACK.json")
    assert all(pair.online.branch.sha(ROOT / name) == digest for name, digest in source["files"].items())
    if phase == "preflight":
        pair.preflight()
        return
    proof = pair.ref.read(out / "PAIR_READBACK.json")
    assert all(pair.online.branch.sha(ROOT / name) == digest for name, digest in proof["files"].items())
    if phase == "compare":
        compare = load("phase_v2371_compare", COMPARISON)
        compare.main(pair)
        return
    assert phase in {"SHORT", "LONG"}
    online, base = pair.online, pair.base
    base.HERE, base.OUT = HERE, out
    base.SCOPE = out / KEY / phase / "drive"
    base.TASKS = out / "CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS = out
    base.Gate = pair.PairedGate

    def short(vehicle, gate, output, task):
        return online.rules.execute(vehicle, gate, output, task, base.current_origin, base.PRIOR.drive.pilot.write)

    base.execute = online.execute if phase == "LONG" else short
    base.main()


if __name__ == "__main__":
    main()
