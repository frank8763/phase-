"""Register the original solver path before entering the frozen screen."""
import hashlib
import importlib.util
import json
import sys

from dispatch import EXP, ORIGINAL, OUT, ROOT, load


def main():
    solver_dir = EXP / "v2281_strong_common_comparison"
    planner = solver_dir / "rpccr_planner.py"
    manifest = json.loads((OUT / "SOURCE_READBACK.json").read_bytes())["files"]
    assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
    sys.path.insert(1, str(solver_dir))
    assert importlib.util.find_spec("rpccr_planner").origin == str(planner)
    original = load(EXP / ORIGINAL.name / "run.py", "phase_v2743_frozen_saved_screen")
    original.main()
    assert sys.modules["rpccr_planner"].__file__ == str(planner)


if __name__ == "__main__":
    main()
