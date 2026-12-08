"""Route independent auditing by frozen condition and its archived prefix."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs

if __name__ == "__main__":
    drive = Path(sys.argv[1])
    settings = inputs.read(drive.parent / "ARM.json")
    anchor = ROOT / settings["prefix_anchor"] if settings["prefix_anchor"] else None
    task = inputs.read(drive / "PUBLIC_TASK.json")
    if task["task_id"].endswith("_static"):
        from static_audit import main
    else:
        from dynamic_audit import main
    main(drive, anchor)
