"""Measure how fixed yaw alternatives affect ideal near-view rays."""
from datetime import datetime,timezone
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
RUNS=ROOT/"runs"
EXP=ROOT/"experiments"
OUT=RUNS/"v2433_a_heading_visibility"
PARENT=RUNS/"v2426_a_late_paired_observation"
TICKS=tuple(range(3750,4751,250))
YAWS=(-.10,-.05,0.,.05,.10)
FLOOR=.24353421020226934


def load(path):
    spec=importlib.util.spec_from_file_location(path.parent.name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inspect(ray,geom,exact,arm):
    source=PARENT/arm/"visible_crossing_A/PEEK/drive/vehicle"
    setup=json.loads((source/"SETUP.json").read_text())
    rect,circ=setup["known"]["known_rectangles"],setup["known"]["known_circles"]
    actor=setup["actor"]
    field=SimpleNamespace(half=np.array([.44,.375]),center_local=np.zeros(2),
                          rectangles=np.asarray(rect),circles=np.asarray(circ),sensor_points=[],
                          sensor_extra=0.,config=SimpleNamespace(lower=-5.,upper=5.))
    with gzip.open(source/"SENSORS.json.gz","rt") as stream:
        scans=json.load(stream)
    output=[]
    for tick in TICKS:
        frame=scans[tick//5]
        assert frame["native_tick"]==tick
        truth=exact.actor_at(actor,np.array([frame["time"]]))[0]
        assert ray.audit_clean(frame,rect,circ,truth)<=2e-7
        rows=[]
        for heading in YAWS:
            direction=math.remainder(float(frame["yaw"])+heading,2*math.pi)
            shifted={**frame,"yaw":float(np.float32(direction))}
            points,known=ray.geometry(shifted,rect,circ)
            delta=points-np.asarray(truth,dtype=np.float32)
            hits=np.sum(delta**2,axis=2)<=float(np.float32(ray.RADIUS))**2
            first=np.where(hits.any(axis=1),hits.argmax(axis=1),ray.SENTINEL)
            known_ranges=ray.GRID[known]
            model=ray.GRID[np.minimum(first,known)]
            significant=np.flatnonzero((known_ranges-model>.1201)&(model>.11)&(model<2.88))
            fixed_y=np.linspace(actor["anchor_xy"][1]-actor["amplitude_m"],
                                actor["anchor_xy"][1]+actor["amplitude_m"],601)
            yaw_cos,yaw_sin=math.cos(direction),math.sin(direction)
            dx=float(actor["anchor_xy"][0]-frame["xy"][0])
            dy=fixed_y-float(frame["xy"][1])
            local=np.abs(np.column_stack((dx*yaw_cos+dy*yaw_sin,-dx*yaw_sin+dy*yaw_cos)))-field.half
            actor_distance=np.linalg.norm(np.maximum(local,0),axis=1)+np.minimum(local.max(axis=1),0.)
            actor_m=float(actor_distance.min()-ray.RADIUS-abs(fixed_y[1]-fixed_y[0])/2-.002)
            static=float(geom.pose_values(field,np.array([[*frame["xy"],direction]]))[0])
            rows.append({"offset_rad":heading,"strong_rays":significant.tolist(),
                         "all_actor_y_clearance_m":actor_m,"static_clearance_m":static,
                         "meets_nominal_geometry_floor":bool(min(actor_m,static)>=FLOOR)})
        output.append({"native_tick":tick,"measured_xy":frame["xy"],"measured_yaw":frame["yaw"],"offsets":rows})
    return {"arm":arm,"rows":output,"source_scan_sha256":hashlib.sha256((source/"SENSORS.json.gz").read_bytes()).hexdigest()}


def main():
    assert os.sched_getaffinity(0)=={4}
    with (OUT/"QUEUE.once").open("x") as f:
        f.write(datetime.now(timezone.utc).isoformat()+"\n")
    pid=os.getpid()
    tick=Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()[19]
    boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    (OUT/"OWNED_CHILD").write_text(f"phase-v2433-a-heading-visibility {pid} {tick} {boot}\n")
    ray=load(EXP/"v2424_exact_ray_observation_support/rays.py")
    geom=load(EXP/"v2398_vertical_refusal_diagnostic/screen.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    rows=[inspect(ray,geom,exact,arm) for arm in ("stationary","active")]
    with (OUT/"drive/RESULT.json").open("x") as f:
        json.dump({"cases":rows,"new_physical_steps":0,"new_formal_tasks":0},f,allow_nan=False,indent=2)
        f.write("\n")


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
