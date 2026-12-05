"""Check the two predeclared dynamic B phase conditions without stepping a plant."""
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2369_b_phase_screen"
PARENT = ROOT / "runs/v2332_dynamic_alternate_phase"
KEY = "visible_crossing_B"
VEHICLE = PARENT / KEY / "REFERENCE/drive/vehicle"
PHASE_SHIFT_SECONDS = (-4, 4)
SEED = 10060101


def main():
    assert os.sched_getaffinity(0) == {4}
    spec = importlib.util.spec_from_file_location("phase_v2369_nominal_geometry", ROOT / "experiments/v2355_crossing_a_visible_start/screen.py")
    geometry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(geometry)
    task_path = PARENT / "TASKS.json"
    setup_path = VEHICLE / "SETUP.json"
    first_path = VEHICLE / "SENSORS.json.gz"
    original = json.loads(task_path.read_text())["tasks"][KEY]
    known = json.loads(setup_path.read_text())["known"]
    field = SimpleNamespace(half=geometry.BODY, center_local=np.zeros(2), sensor_points=[], sensor_extra=0.,
        rectangles=np.asarray(known["known_rectangles"], np.float32).astype(float),
        circles=np.asarray(known["known_circles"], np.float32).astype(float),
        config=SimpleNamespace(lower=-5., upper=5.))
    actor = original["actor"]
    initial_actor = (np.asarray(actor["anchor_xy"]) + np.asarray(actor["axis_xy"])
                     * actor["amplitude_m"] * np.sin(original["phase"]))
    with gzip.open(first_path, "rt") as stream:
        recorded = np.asarray(json.load(stream)[0]["raw_lidar"]) * 3.
    modelled = geometry.sampled_ranges(original["start_xy"], field.rectangles,
        [*field.circles, [*initial_actor, actor["radius_m"]]])
    error = float(np.max(abs(recorded-modelled)))
    assert error <= 2e-7, error
    checks = []
    for offset in PHASE_SHIFT_SECONDS:
        definition = {**original, "phase": original["phase"]+offset*actor["omega_rad_s"],
                      "oracle_wait_s": original["oracle_wait_s"]-offset, "seed": SEED}
        row, task = geometry.candidate(definition, field, original["start_xy"][0], 0.)
        checks.append({"phase_shift_s": offset, "screen": row, "reference_task": task})
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"registered_conditions": checks, "parent_sampling_error_m": error,
                   "parent_input_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                                           for path in (task_path, setup_path, first_path)},
                   "new_physical_steps": 0, "new_formal_tasks": 0}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
