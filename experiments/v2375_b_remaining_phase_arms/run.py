"""Run only the unused B legs with the full independent audit binding."""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BATCH = ROOT / "runs/v2375_b_remaining_phase_arms"
spec = importlib.util.spec_from_file_location("phase_v2375_registered_entry", ROOT / "experiments/v2371_b_shifted_phase_pairs/run.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)
entry.HERE, entry.BATCH, entry.COMPARISON = HERE, BATCH, HERE / "compare.py"
original_pair = entry.paired


def paired(condition):
    pair = original_pair(condition)
    pair.load = entry.load
    return pair


entry.paired = paired


if __name__ == "__main__":
    condition, stage = sys.argv[1:]
    if stage == "recover-short":
        from audit import recover_short
        recover_short(paired(condition))
    else:
        entry.main()
