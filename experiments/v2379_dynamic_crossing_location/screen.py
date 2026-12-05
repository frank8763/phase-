"""Check new crossing locations against the frozen scene, sensor and reference bounds."""
from datetime import datetime, timezone
import gzip
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2379_dynamic_crossing_location"
PARENT = ROOT / "runs/v2332_dynamic_alternate_phase"
VEHICLE = PARENT / "visible_crossing_B/REFERENCE/drive/vehicle"


def read(path):
    return json.loads(path.read_text())


def sweep_margins(field, actor):
    samples = np.linspace(-actor["amplitude_m"], actor["amplitude_m"], 4097)
    points = np.asarray(actor["anchor_xy"])+samples[:, None]*np.asarray(actor["axis_xy"])
    distance = np.min(5.-abs(points), axis=1)
    for x, y, half_x, half_y in field.rectangles:
        distance = np.minimum(distance, np.linalg.norm(np.maximum(abs(points-[x, y])-[half_x, half_y], 0.), axis=1))
    for x, y, radius in field.circles:
        distance = np.minimum(distance, np.linalg.norm(points-[x, y], axis=1)-radius)
    reserve = (samples[1]-samples[0])/2 + actor["radius_m"]
    protected = np.linalg.norm(np.maximum(abs(points)-.8, 0.), axis=1)
    return float(distance.min()-reserve), float(protected.min()-reserve)


def main():
    assert os.sched_getaffinity(0) == {4}
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    pid = os.getpid()
    start_ticks = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    (OUT / "OWNED_CHILD").write_text(f"phase-v2379-crossing-location {pid} {start_ticks} {boot}\n")
    spec = importlib.util.spec_from_file_location("phase_v2379_ideal_geometry", ROOT / "experiments/v2355_crossing_a_visible_start/screen.py")
    geometry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(geometry)
    old = read(PARENT / "TASKS.json")["tasks"]["visible_crossing_B"]
    known = read(VEHICLE / "SETUP.json")["known"]
    field = SimpleNamespace(half=geometry.BODY, center_local=np.zeros(2), sensor_points=[], sensor_extra=0.,
        rectangles=np.asarray(known["known_rectangles"], np.float32).astype(float),
        circles=np.asarray(known["known_circles"], np.float32).astype(float),
        config=SimpleNamespace(lower=-5., upper=5.))
    actor = old["actor"]
    old_xy = np.asarray(actor["anchor_xy"])+np.asarray(actor["axis_xy"])*actor["amplitude_m"]*np.sin(old["phase"])
    with gzip.open(VEHICLE / "SENSORS.json.gz", "rt") as stream:
        original = np.asarray(json.load(stream)[0]["raw_lidar"])*3
    modelled = geometry.sampled_ranges(old["start_xy"], field.rectangles, [*field.circles, [*old_xy, actor["radius_m"]]])
    error = float(np.max(abs(original-modelled)))
    assert error <= 2e-7
    rows = []
    for shift in (-.30, .30):
        anchor = [actor["anchor_xy"][0]+shift, actor["anchor_xy"][1]]
        definition = {**old, "actor": {**actor, "anchor_xy": anchor}, "seed": 10060102,
                      "oracle_wait_s": old["oracle_wait_s"]-shift/geometry.SPEED}
        static, junction = sweep_margins(field, definition["actor"])
        definition["actor_static_clearance_lower_m"] = static
        result, task = geometry.candidate(definition, field, old["start_xy"][0], 0.)
        initial_distance = float(np.linalg.norm(np.asarray(anchor)-old["start_xy"]))
        eligible = (result["geometrically_eligible"] and static >= .15 and junction >= .15
                    and actor["amplitude_m"]+actor["radius_m"] < initial_distance < 3.)
        rows.append({"crossing_shift_m": shift, "eligible_for_physical_reference": eligible,
                     "actor_sweep_static_lower_m": static, "actor_sweep_junction_lower_m": junction,
                     "initial_actor_anchor_distance_m": initial_distance, "reference_task": task, "screen": result})
    report = {"registered_conditions": rows, "parent_actual_sensor_error_m": error,
              "new_physical_steps": 0, "new_formal_tasks": 0}
    (OUT / "drive/RESULT.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
