"""Run the original two-direction lattice with a larger design reserve."""
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2410_static_tracking_reserve"
FLOOR = .30


def main():
    source = ROOT / "experiments/v2394_north_south_static_course/screen.py"
    spec = importlib.util.spec_from_file_location("phase_v2410_original_lattice", source)
    planner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(planner)
    planner.OUT, planner.FLOOR = OUT, FLOOR
    planner.main()
    path = OUT / "drive/RESULT.json"
    result = json.loads(path.read_text())
    result["registered_design_floor_m"] = FLOOR
    result["original_design_floor_m"] = .26
    for row in result["cases"]:
        if row["status"] == "PLANNED_FULL_POSE":
            assert row["continuous_clearance_m"] >= FLOOR
    path.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
