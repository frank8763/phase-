"""Select a single fixed reverse route from a prespecified geometric tracking screen."""
from datetime import datetime, timezone
import itertools
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
from numpy.polynomial import Polynomial

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2383_static_reverse_route_screen"
PARENT = ROOT / "runs/v2330_static_terminal_alignment"
KEY = "east_west_aligned"
STARTS = (-1.40, -1.65, -1.90)
ENDS = (-3.05, -3.25, -3.45)
LATERAL = np.linspace(-.04, .04, 9)
HEADING = np.linspace(-.08, .08, 9)
FLOOR = .24353421020226934
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
from exact_footprint import pose_values


def interpolate(path):
    step = np.linalg.norm(np.diff(path[:, :2], axis=0), axis=1)
    arc = np.r_[0., np.cumsum(step)]
    target = np.union1d(arc, np.linspace(0., arc[-1], math.ceil(arc[-1]/.003)+1))
    dense = np.column_stack([np.interp(target, arc, col) for col in path.T])
    return dense, float(np.max(abs(np.diff(path[:, 2])/step)))


def bounds(path, field, start_x):
    dense, curvature = interpolate(path)
    radius = float(np.linalg.norm(field.half))
    yaw = dense[:, 2]
    tangent = np.column_stack((np.cos(yaw), np.sin(yaw)))
    normal = np.column_stack((-tangent[:, 1], tangent[:, 0]))
    center = dense[:, :2]+.30*tangent
    segment = np.linalg.norm(np.diff(dense[:, :2], axis=0), axis=1)
    angular_segment = abs(np.diff(yaw))
    nominal = float(pose_values(field, np.column_stack((center, yaw))).min()-.5*np.max(segment+(.30+radius)*angular_segment))
    terminal = dense[:, 0] <= start_x
    minimum = math.inf
    for translation, angle in itertools.product(LATERAL, HEADING):
        poses = np.column_stack((center[terminal]+translation*normal[terminal], yaw[terminal]+angle))
        minimum = min(minimum, float(pose_values(field, poses).min()))
    grid_slack = (LATERAL[1]-LATERAL[0])/2 + radius*(HEADING[1]-HEADING[0])/2
    curve_slack = .5*float(np.max(segment+(.34+radius)*angular_segment))
    return {"nominal_full_route_lower_m": nominal, "maximum_sampled_curvature_m_inv": curvature,
            "terminal_tracking_sample_minimum_m": minimum, "terminal_tracking_continuous_lower_m": minimum-grid_slack-curve_slack,
            "continuous_deduction_m": grid_slack+curve_slack}


def variant(path, start, end):
    nearest = int(np.argmin(abs(path[:, 0]-start)))
    x0, y0, yaw0 = path[nearest]
    x1, y1 = end, path[-1, 1]
    span = x1-x0
    slope = math.tan(yaw0)
    initial_curvature = (math.tan(path[nearest+1, 2])-math.tan(path[nearest-1, 2]))/(path[nearest+1, 0]-path[nearest-1, 0])
    terms = [y0, span*slope, span**2*initial_curvature/2]
    rhs = [y1-sum(terms), -terms[1]-2*terms[2], -2*terms[2]]
    high = np.linalg.solve([[1, 1, 1], [3, 4, 5], [6, 12, 20]], rhs)
    curve = Polynomial([*terms, *high])
    t = np.linspace(0., 1., math.ceil(abs(span)/.01)+1)
    transition = np.column_stack((x0+t*span, curve(t), math.pi+np.arctan(curve.deriv()(t)/span)))
    transition[-1] = [end, y1, math.pi]
    tail = np.linspace(end, path[-1, 0], math.ceil(abs(end-path[-1, 0])/.01)+1)[1:]
    route = np.vstack((path[:nearest+1], transition[1:], np.column_stack((tail, np.full(len(tail), y1), np.full(len(tail), math.pi)))))
    return route, x0


def main():
    assert os.sched_getaffinity(0) == {4}
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    pid = os.getpid()
    ticks = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    (OUT / "OWNED_CHILD").write_text(f"phase-v2383-static-reverse-geometry {pid} {ticks} {boot}\n")
    task = json.loads((PARENT / "TASKS.json").read_text())["tasks"][KEY]
    path = np.asarray(task["path"])
    setup = PARENT / KEY / "REFERENCE/drive/vehicle/SETUP.json"
    known = json.loads(setup.read_text())["known"]
    field = SimpleNamespace(half=np.array([.44, .375]), center_local=np.zeros(2),
        rectangles=np.asarray(known["known_rectangles"]), circles=np.asarray(known["known_circles"]),
        sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    baseline = bounds(path, field, max(STARTS))
    variants = []
    routes = []
    for start, end in itertools.product(STARTS, ENDS):
        route, cut = variant(path, start, end)
        metrics = bounds(route, field, max(STARTS))
        eligible = (metrics["nominal_full_route_lower_m"] >= .26 and metrics["maximum_sampled_curvature_m_inv"] <= .706
                    and metrics["terminal_tracking_continuous_lower_m"] >= FLOOR+.002)
        variants.append({"registered_start_x_m": start, "actual_join_x_m": cut, "terminal_alignment_x_m": end,
                         "eligible_for_physical_reference": eligible, **metrics})
        routes.append(route)
    eligible = [idx for idx, row in enumerate(variants) if row["eligible_for_physical_reference"]]
    selected = max(eligible, key=lambda idx: variants[idx]["terminal_tracking_continuous_lower_m"]) if eligible else None
    route = None if selected is None else {**task, "path": routes[selected].tolist(),
        "continuous_static_clearance_lower_m": variants[selected]["nominal_full_route_lower_m"],
        "max_route_curvature_m_inv": variants[selected]["maximum_sampled_curvature_m_inv"]}
    result = {"original_geometry": baseline, "registered_route_variants": variants, "selected_index": selected,
              "selected_task": route, "new_physical_steps": 0, "new_formal_tasks": 0}
    (OUT / "drive/RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
