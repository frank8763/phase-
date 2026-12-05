"""Evaluate predeclared joint phase and position changes on saved references."""
from datetime import datetime, timezone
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
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2405_joint_crossing_screen"
LOCATION = RUNS / "v2379_dynamic_crossing_location/drive/RESULT.json"
REFERENCES = RUNS / "v2381_shifted_crossing_references"
KEY = "visible_crossing_B"
SEED = 10060104
CASES = (("minus30", -.30, 4.), ("plus30", .30, -4.))


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def actor_at(actor, time, phase):
    displacement = actor["amplitude_m"] * np.sin(actor["omega_rad_s"]*time + phase)
    return np.asarray(actor["anchor_xy"]) + displacement[:, None]*np.asarray(actor["axis_xy"])


def screen(ideal, measured, row, label, offset):
    old = row["reference_task"]
    actor = old["actor"]
    phase, wait = old["phase"] + offset*actor["omega_rad_s"], old["oracle_wait_s"] - offset
    assert wait > 0 and np.isclose(wait/.05, round(wait/.05), atol=1e-8, rtol=0)
    shifted = {**old, "phase": phase, "oracle_wait_s": wait, "seed": SEED}
    reference_scope = REFERENCES / label / KEY / "REFERENCE/drive"
    vehicle = reference_scope / "vehicle"
    outcome = read(reference_scope / "RESULT.json")
    assert outcome["development_pose_arrival"] and outcome["stop_native"] == 2200
    known = read(vehicle / "SETUP.json")["known"]
    field = SimpleNamespace(half=ideal.BODY, center_local=np.zeros(2), sensor_points=[], sensor_extra=0.,
        rectangles=np.asarray(known["known_rectangles"], np.float32).astype(float),
        circles=np.asarray(known["known_circles"], np.float32).astype(float),
        config=SimpleNamespace(lower=-5., upper=5.))
    geometric, task = ideal.candidate(shifted, field, old["start_xy"][0], 0.)
    trace_file = vehicle / "NATIVE_TRACE.npz"
    start_tick, new_wait_tick = round(old["oracle_wait_s"]*100), round(wait*100)
    with np.load(trace_file, allow_pickle=False) as trace:
        time, poses, actor_mocap = trace["time"], trace["qpos"], trace["mocap_pos"][:, 0, :2]
        assert len(time) == outcome["actual_native"] and np.allclose(np.diff(time), .01, atol=1e-10, rtol=0)
        assert np.max(np.abs(actor_at(actor, time, old["phase"])-actor_mocap)) <= 1e-7
        wait_time = np.arange(1, new_wait_tick+1)*.01
        wait_pose = poses[np.minimum(np.arange(new_wait_tick), start_tick-1)]
        margin_wait = measured.clearance(wait_pose, actor_at(actor, wait_time, phase), actor).min()-.002
        moving = measured.clearance(poses[start_tick:], actor_at(actor, time[start_tick:]-offset, phase), actor)-.002
    static_ranges = ideal.sampled_ranges(task["start_xy"], field.rectangles, field.circles)
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        original = np.asarray(json.load(stream)[0]["raw_lidar"])*3.
    original_actor = actor_at(actor, np.array([0.]), old["phase"])[0]
    reconstructed = ideal.sampled_ranges(task["start_xy"], field.rectangles,
                                         [*field.circles, [*original_actor, actor["radius_m"]]])
    assert np.max(np.abs(original-reconstructed)) <= 2e-7
    horizon = np.arange(361)*.05
    visible = []
    for p in actor_at(actor, horizon, phase):
        returns = ideal.sampled_ranges(task["start_xy"], field.rectangles, [*field.circles, [*p, actor["radius_m"]]])
        visible.append(bool(np.any((static_ranges-returns > .1201) & (returns > .11) & (returns < 2.88))))
    first = next((float(t) for t, present in zip(horizon, visible, strict=True) if present), None)
    assert -2.8 <= actor["anchor_xy"][0] <= -2.1
    strip = min(geometric["static_route_lower_m"], -2.8-task["start_xy"][0]-ideal.BODY[0]-actor["radius_m"])-.002
    evidence = {"wait": float(margin_wait), "drive": float(moving[:-2200].min()), "stop": float(moving[-2200:].min())}
    qualified = (min(evidence.values()) >= .18 and geometric["fixed_wait_reference_lower_m"] >= .18
                 and geometric["static_route_lower_m"] >= ideal.PREDICTED_GATE+.002 and strip >= ideal.PREDICTED_GATE
                 and first is not None and row["actor_sweep_static_lower_m"] >= .15
                 and row["actor_sweep_junction_lower_m"] >= .15)
    frozen = [reference_scope / "RESULT.json", vehicle / "SETUP.json", trace_file, vehicle / "SENSORS.json.gz"]
    return {"label": label, "crossing_shift_m": row["crossing_shift_m"], "phase_shift_s": offset,
            "reference_task": task, "ideal": geometric, "archived_pose_actor_lower_m": evidence,
            "first_geometric_return_s": first, "public_strip_lower_m": float(strip),
            "eligible_for_physical_reference": qualified,
            "archived_inputs": {str(path.relative_to(ROOT)): sha(path) for path in frozen}}


def main():
    assert os.sched_getaffinity(0) == {4}
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    pid = os.getpid()
    ticks = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    (OUT / "OWNED_CHILD").write_text(f"phase-v2405-joint-crossing-screen {pid} {ticks} {boot}\n")
    ideal = load(EXP / "v2355_crossing_a_visible_start/screen.py")
    measured = load(EXP / "v2370_b_phase_reference_geometry/screen.py")
    proposals = {row["crossing_shift_m"]: row for row in read(LOCATION)["registered_conditions"]}
    rows = [screen(ideal, measured, proposals[shift], label, phase) for label, shift, phase in CASES]
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"registered_conditions": rows, "location_input_sha256": sha(LOCATION),
                   "new_physical_steps": 0, "new_formal_tasks": 0}, stream, allow_nan=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
