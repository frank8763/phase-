"""Compute a public-strip stationary clearance and offline visibility on fixed tasks."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = ROOT / "runs/v2379_dynamic_crossing_location/drive/RESULT.json"
OUT = ROOT / "runs/v2380_unobserved_start_hold"
STRIP = (-2.80, -2.10)


def main():
    assert os.sched_getaffinity(0) == {4}
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    pid = os.getpid()
    ticks = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    (OUT / "OWNED_CHILD").write_text(f"phase-v2380-unobserved-hold {pid} {ticks} {boot}\n")
    spec = importlib.util.spec_from_file_location("phase_v2380_rays", ROOT / "experiments/v2355_crossing_a_visible_start/screen.py")
    ray = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ray)
    setup = ROOT / "runs/v2332_dynamic_alternate_phase/visible_crossing_B/REFERENCE/drive/vehicle/SETUP.json"
    known = json.loads(setup.read_text())["known"]
    rectangles = np.asarray(known["known_rectangles"], np.float32).astype(float)
    circles = np.asarray(known["known_circles"], np.float32).astype(float)
    proposed = json.loads(PARENT.read_text())["registered_conditions"]
    assert [item["crossing_shift_m"] for item in proposed] == [-.30, .30]
    results = []
    for item in proposed:
        task = item["reference_task"]
        actor = task["actor"]
        start = task["start_xy"]
        assert task["start_yaw"] == 0. and actor["axis_xy"][0] == 0
        assert STRIP[0] <= actor["anchor_xy"][0] <= STRIP[1]
        fixed_pose = min(item["screen"]["static_route_lower_m"], STRIP[0]-start[0]-ray.BODY[0]-actor["radius_m"])-.002
        static = ray.sampled_ranges(start, rectangles, circles)
        times = np.arange(round(task["oracle_wait_s"]/.05)+1)*.05
        centers = np.asarray(actor["anchor_xy"])+np.asarray(actor["axis_xy"]) * (
            actor["amplitude_m"]*np.sin(actor["omega_rad_s"]*times+task["phase"]))[:, None]
        counts = []
        for location in centers:
            returns = ray.sampled_ranges(start, rectangles, [*circles, [*location, actor["radius_m"]]])
            counts.append(int(np.count_nonzero((static-returns > .1201) & (returns > .11) & (returns < 2.88))))
        visible = np.flatnonzero(counts)
        results.append({"crossing_shift_m": item["crossing_shift_m"], "fixed_pose_public_strip_clearance_m": fixed_pose,
            "fixed_pose_above_predictive_floor": fixed_pose >= ray.PREDICTED_GATE,
            "first_good_geometric_return_s": float(times[visible[0]]) if len(visible) else None,
            "strong_scan_opportunities": len(visible), "wait_evaluated_s": float(times[-1]), "max_strong_rays": max(counts)})
    result = {"public_actor_center_x_limits_m": STRIP, "checks": results, "geometry_only": True,
              "actor_truth_used_only_for_offline_visibility": True, "new_physical_steps": 0, "new_formal_tasks": 0}
    (OUT / "drive/RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
