"""Compare practical A viewpoints against the measured sensing limitation."""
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
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2419_a_viewpoint_binding"
SOURCES = ("v2356_crossing_a_visible_reference", "v2362_crossing_a_second_visible_reference")
VIEWS = (0.0, .20, .40)
CLOCK = (0., 10., 20., 27.5, 30.)
RANGE_ERROR = (.01, .05)


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def read(path):
    return json.loads(path.read_text())


def view(room, ray, start, trace_y, static_circles, actor):
    x = actor["anchor_xy"][0]
    radius = actor["radius_m"]
    static = ray.sampled_ranges(start, room.rectangles, static_circles)

    def ranges(y):
        return ray.sampled_ranges(start, room.rectangles, [*static_circles, [x,y,radius]])

    lookup = np.array([ranges(value) for value in trace_y])
    rows = []
    for when in CLOCK:
        y = actor["anchor_xy"][1] + actor["amplitude_m"]*np.sin(actor["omega_rad_s"]*when+actor["phase_rad"])
        actual = ranges(y)
        strong = int(np.count_nonzero((static-actual>.1201)&(actual>.11)&(actual<2.88)))
        delta = np.max(np.abs(lookup-actual),axis=1)
        intervals = []
        for tolerance in RANGE_ERROR:
            eligible = trace_y[delta<=tolerance]
            spread = (float(eligible.min()),float(eligible.max())) if len(eligible) else None
            intervals.append({"range_tolerance_m":tolerance,"outer_y_bound_at_fixed_actor_x_m":spread,
                              "grid_values":len(eligible),"y_diameter_m":spread[1]-spread[0] if spread else None})
        rows.append({"time_s":when,"strong_returns":strong,"consistent_y":intervals})
    return rows


def inspect(ray, source):
    vehicle = RUNS/source/"visible_crossing_A/REFERENCE/drive/vehicle"
    setup = read(vehicle/"SETUP.json")
    actor = setup["actor"]
    task = read(RUNS / source / "TASKS.json")["tasks"]["visible_crossing_A"]
    assert task["start_yaw"] == 0. and actor["axis_xy"] == [0., 1.]
    start = np.asarray(task["start_xy"])
    rectangles=np.asarray(setup["known"]["known_rectangles"],np.float32).astype(float)
    circles=np.asarray(setup["known"]["known_circles"],np.float32).astype(float).tolist()
    room=SimpleNamespace(half=ray.BODY,center_local=np.zeros(2),rectangles=rectangles,
                         circles=np.asarray(circles),sensor_points=[],sensor_extra=0.,
                         config=SimpleNamespace(lower=-5.,upper=5.))
    y0=actor["anchor_xy"][1]+actor["amplitude_m"]*np.sin(actor["phase_rad"])
    model=ray.sampled_ranges(start,rectangles,[*circles,[actor["anchor_xy"][0],y0,actor["radius_m"]]])
    with gzip.open(vehicle/"SENSORS.json.gz","rt") as f:
        initial = json.load(f)[0]
        assert np.array_equal(np.asarray(initial["xy"], np.float32), start.astype(np.float32))
        raw = np.asarray(initial["raw_lidar"])*3.
    assert np.max(np.abs(raw-model))<=2e-7
    track=actor["anchor_xy"][1]+np.linspace(-actor["amplitude_m"],actor["amplitude_m"],801)
    rows=[]
    for dx in VIEWS:
        poses=np.column_stack((np.linspace(start[0],start[0]+dx,81),np.full(81,start[1]),np.zeros(81)))
        bounds=ray.pose_values(room,poses)
        static=float(bounds.min()-dx/160)
        # All y values in the public actor sweep are covered by this longitudinal lower bound.
        actor_lower=float(actor["anchor_xy"][0]-poses[:,0].max()-ray.BODY[0]-actor["radius_m"]-.002)
        scan=view(room,ray,start+[dx,0.],track,circles,actor)
        rows.append({"forward_offset_m":dx,"predicted_geometry_floor_m":min(static,actor_lower),
                     "static_lower_m":static,"all_actor_y_clearance_lower_m":actor_lower,
                     "candidate_geometry":bool(min(static,actor_lower)>=ray.PREDICTED_GATE),
                     "measurement_sensitivity":scan})
    return {"source":source,"a_priori_actor_x_fixed_only_for_ray_evaluation":True,"viewpoints":rows}


def main():
    assert os.sched_getaffinity(0)=={4}
    with (OUT/"QUEUE.once").open("x") as f:
        f.write(datetime.now(timezone.utc).isoformat()+"\n")
    pid=os.getpid()
    tick=Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()[19]
    boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    (OUT/"OWNED_CHILD").write_text(f"phase-v2419-a-viewpoint-binding-geometry {pid} {tick} {boot}\n")
    ray=load(EXP/"v2355_crossing_a_visible_start/screen.py")
    records=[inspect(ray,s) for s in SOURCES]
    with (OUT/"drive/RESULT.json").open("x") as f:
        json.dump({"cases":records,"new_physical_steps":0,"new_formal_tasks":0},f,allow_nan=False,indent=2)
        f.write("\n")


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
