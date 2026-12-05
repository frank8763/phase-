"""Qualify complete braking at the frozen causal crossing frames."""
import fcntl
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2305_crossing_brake"
TIMES = np.arange(2201) * .01
SHORT = 329


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def contract_cells(cells, axis_only, union):
    cells = np.asarray(cells, dtype=float)
    if axis_only:
        cells = cells[(cells[:, 2, 0] <= 0) & (cells[:, 3, 0] >= 0)].copy()
        cells[:, 2:, 0] = 0.0
    assert len(cells)
    lo, hi = union.future_cells(cells, TIMES)
    if axis_only:
        lo[:, :, 0] = cells[None, :, 0, 0]
        hi[:, :, 0] = cells[None, :, 1, 0]
    assert np.all(lo <= hi)
    return lo, hi


def dynamic_lower(geometry, footprint, poses, lo, hi):
    count, cells, _ = lo.shape
    values = geometry.paired_rectangle_clearance(
        footprint, np.repeat(poses, cells, axis=0),
        ((lo + hi) * .5).reshape(-1, 2), ((hi - lo) * .5).reshape(-1, 2),
    )
    return values.reshape(count, cells).min(axis=1)


def brake_at(kernel, allocator, scan, native, setup):
    tick = scan["native_tick"]
    assert tick > 0
    q = native["qpos"][tick-1]
    qv = native["qvel"][tick-1]
    ctrl = native["ctrl"][tick-1]
    yaw = math.atan2(2 * (q[3]*q[6] + q[4]*q[5]), 1 - 2 * (q[5]**2 + q[6]**2))
    assert math.dist(q[:2], scan["xy"]) <= 1e-12
    speed = float(qv[0] * math.cos(yaw) + qv[1] * math.sin(yaw))
    lateral = float(-qv[0] * math.sin(yaw) + qv[1] * math.cos(yaw))
    packet = {
        "body": [*q[:2], yaw, speed, float(qv[5])],
        "steering": {"position": q[[7, 9]], "velocity": qv[[6, 8]]},
        "controller_memory": {"last_ctrl": ctrl[setup["actuator_ids"]], "integral": 0.0},
    }
    initial = kernel.initial(packet)
    initial["state"][4] = lateral
    predictor = kernel.Predictor(kernel.public_setup(setup), initial, kernel.PARAMETERS)
    predictor.adapter = allocator(setup)
    predictor.adapter.last = np.asarray(initial["last_ctrl"]).copy()
    predictor.adapter.integral = initial["integral"]
    states = [predictor.state.copy()]
    commands = []
    for _ in range(len(TIMES) - 1):
        state, command = predictor.step(0.0, 0.0, False)
        states.append(state)
        commands.append(command)
    states, commands = np.asarray(states), np.asarray(commands)
    limits = np.asarray(setup["limits"])
    rates = np.asarray(setup["slew_per_second"]) * .01
    legal = bool(
        np.isfinite(states).all() and np.isfinite(commands).all()
        and np.all(commands >= limits[:, 0] - 1e-10)
        and np.all(commands <= limits[:, 1] + 1e-10)
        and np.all(abs(np.diff(np.vstack([initial["last_ctrl"], commands]), axis=0)) <= rates + 1e-10)
        and np.all(np.max(abs(states[:, 3:6]), axis=0) <= [.13, .03, .16])
        and np.max(np.linalg.norm(states[-50:, 3:5], axis=1)) <= .03
        and np.max(abs(states[-50:, [5, 7]])) <= .03
    )
    return states, commands, legal


def course(scorer, kernel, allocator, tracker, union, geometry_value, task_name):
    path = scorer.CROSSINGS / task_name / "REFERENCE/drive"
    ref_release = ROOT / "runs" / (
        f"phase-v2299-{task_name.lower().replace('_','-')}-20261205-transport/REMOTE_CLOSURE.json")
    assert read(ref_release)["verified_members"] > 0
    filenames = ("vehicle/SETUP.json", "vehicle/NATIVE_TRACE.npz", "vehicle/INITIAL_STATE.npz",
                 "vehicle/SENSORS.json.gz", "vehicle/BODY_COMMANDS.json", "vehicle/CONTACTS.json.gz",
                 "REPLAY.json", "INDEPENDENT_AUDIT.json", "ACTOR_AUDIT.json", "TRACE_AUDIT.json")
    fingerprints = {str((path / name).relative_to(ROOT)): digest(path / name) for name in filenames}
    fingerprints[str(ref_release.relative_to(ROOT))] = digest(ref_release)
    for name in filenames[-4:]:
        assert read(path / name)["passed"]
    frames_path = ROOT / "runs/v2301_crossing_motion_class" / f"speed_acceleration_{task_name}_FRAMES.jsonl"
    fingerprints[str(frames_path.relative_to(ROOT))] = digest(frames_path)
    frames = [json.loads(line) for line in frames_path.read_text().splitlines()]
    blocked = [row["native_tick"] for row in frames if row.get("sampled_dynamic_clearance_lower_m", 1.) < .15]
    assert len(blocked) == {"visible_crossing_A": 7, "visible_crossing_B": 46}[task_name]
    first = blocked[0]
    targets = set()
    for tick in blocked:
        targets.update(range(tick-100, tick+1, 5))

    setup = read(path / "vehicle/SETUP.json")
    actor = setup["actor"]
    assert (actor["axis_xy"] == [0., 1.] and actor["maximum_speed_m_s"] <= .08
            and actor["amplitude_m"] * actor["omega_rad_s"]**2 <= .005)
    # Used only by the evaluator, never by the tracker or the command model.
    true_anchor = np.asarray(actor["anchor_xy"])
    true_axis = np.asarray(actor["axis_xy"])
    known = setup["known"]
    rect, circ = known["known_rectangles"], known["known_circles"]
    footprint = SimpleNamespace(half=np.array([.44, .375]), center_local=np.zeros(2),
                                rectangles=np.asarray(rect), circles=np.asarray(circ),
                                sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    scans = scorer.load_scans(path / "vehicle/SENSORS.json.gz")
    with np.load(path / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as data:
        native = {name: data[name] for name in ("qpos", "qvel", "ctrl")}
    floor = kernel.REQUIRED
    belief = tracker.Tracker()
    rows = []
    best = {}
    last_target = max(targets)
    for scan in scans:
        tick = scan["native_tick"]
        if tick > last_target:
            break
        rays = scorer.measured_rays(scan)
        if belief.bounds is None and not tracker.capsule_constraints(rays, rect, circ)[2]:
            continue
        _, estimate = belief.update_rays(rays, rect, circ, scan["time"])
        if tick not in targets:
            continue
        states, commands, legal = brake_at(kernel, allocator, scan, native, setup)
        poses = states[:, :3]
        static = geometry_value(footprint, poses)
        phase = (scan["time"] + TIMES) * actor["omega_rad_s"] + actor["phase_rad"]
        true_positions = true_anchor + (np.sin(phase) * actor["amplitude_m"])[:, None] * true_axis
        row = {"native_tick": tick, "nominal_deficit_frame": tick in blocked,
               "measured_forward_speed_m_s": float(states[0, 3]), "legal_full_stop": legal,
               "static_lower_m": float(static.min()) - .002, "modes": {}}
        for mode in ("declared_speed_acceleration", "declared_transverse_axis"):
            lo, hi = contract_cells(estimate["outer_state_cells"], mode.endswith("_axis"), union)
            bounds = dynamic_lower(tracker, footprint, poses, lo, hi)
            excess = float(np.max(np.min(np.max(np.maximum(lo - true_positions[:, None],
                                                            true_positions[:, None] - hi), axis=2), axis=1)))
            short = float(np.minimum(bounds[:SHORT], static[:SHORT]).min()) - .002
            full = float(np.minimum(bounds, static).min()) - .002
            eligible = legal and full >= floor and excess <= 1e-7 and states[0, 3] >= .03
            row["modes"][mode] = {"short_lower_m": short, "full_lower_m": full,
                                  "evaluator_maximum_center_excess_m": excess,
                                  "passes": bool(eligible)}
            if eligible and first-100 <= tick <= first:
                best[mode] = (row, states, commands)
        rows.append(row)
    assert len(rows) == len(targets)
    selected = None
    for mode in ("declared_speed_acceleration", "declared_transverse_axis"):
        if mode in best:
            row, states, commands = best[mode]
            selected = {"mode": mode, **{k: v for k, v in row.items() if k != "modes"},
                        "geometry": row["modes"][mode]}
            prediction = OUT / f"{task_name}_BRAKE_PREDICTION.npz"
            assert not prediction.exists()
            np.savez_compressed(prediction, states=states, ctrl=commands)
            selected["prediction_sha256"] = digest(prediction)
            break
    with (OUT / f"{task_name}_SCREEN.jsonl").open("x") as stream:
        for row in rows:
            stream.write(json.dumps(row, allow_nan=False) + "\n")
    counts = {}
    for mode in ("declared_speed_acceleration", "declared_transverse_axis"):
        metrics = [row["modes"][mode] for row in rows]
        counts[mode] = {
            "coverage_violations": sum(row["evaluator_maximum_center_excess_m"] > 1e-7 for row in metrics),
            "short_gate_pass": sum(row["short_lower_m"] >= floor for row in metrics),
            "full_gate_pass": sum(row["passes"] for row in metrics),
            "minimum_full_lower_m": min(row["full_lower_m"] for row in metrics),
        }
    return {"task": task_name, "frames": len(rows), "blocked": len(blocked), "first_deficit_tick": first,
            "counts": counts, "selected": selected, "source_sha256": fingerprints}


def main():
    assert os.sched_getaffinity(0) == {2}
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        scorer = load("v2300_causal_inputs", ROOT / "experiments/v2300_crossing_observability/analyze.py")
        import motion_tracker
        import union_belief
        from exact_footprint import pose_values

        motion_tracker.SPEED = union_belief.SPEED = .08
        motion_tracker.ACCEL = union_belief.ACCEL = .005
        kernel = load("v1067_stop_prediction", ROOT / "experiments/v1067_causal_replan_brake_reserve/kernel.py")
        base = load("v1003_allocator_metadata", ROOT / "experiments/v1003_causal_recovery_execution/predictor.py")
        production = load("v856_actual_brake_allocator", ROOT / "experiments/v856_nav2_foundation/vehicle_control.py")

        def allocator(setup):
            return base.Metadata.make(production.Adapter, setup)

        result = {"physical_steps": 0, "formal_task": False, "required_raw_m": kernel.REQUIRED,
                  "cases": [course(scorer, kernel, allocator, motion_tracker, union_belief, pose_values,
                                   f"visible_crossing_{suffix}")
                            for suffix in ("A", "B")]}
        with (OUT / "SCREEN.json").open("x") as stream:
            json.dump(result, stream, allow_nan=False, indent=2)
            stream.write("\n")
        for item in result["cases"]:
            print(item["task"], item["frames"], item["counts"], item["selected"], flush=True)


if __name__ == "__main__":
    main()
