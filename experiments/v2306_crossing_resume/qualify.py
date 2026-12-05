"""Qualify a fixed short continuation using fresh measurements on the stopped branches."""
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
OUT = ROOT / "runs/v2306_crossing_resume"
BRAKE = ROOT / "runs/v2305_crossing_brake"
TIMES = np.arange(2301) * .01
OFFSETS = (100, 400, 700, 1000, 1300, 1600, 1900)
SPEED = .08
ACCELERATION = .005


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    handler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(handler)
    return handler


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def model_inputs(native, tick, setup, initial):
    q = native["qpos"][tick-1]
    v = native["qvel"][tick-1]
    yaw = math.atan2(2 * (q[3]*q[6] + q[4]*q[5]), 1 - 2 * (q[5]**2 + q[6]**2))
    forward = float(v[0]*math.cos(yaw) + v[1]*math.sin(yaw))
    lateral = float(-v[0]*math.sin(yaw) + v[1]*math.cos(yaw))
    packet = {
        "body": [*q[:2], yaw, forward, float(v[5])],
        "steering": {"position": q[[7, 9]], "velocity": v[[6, 8]]},
        "controller_memory": {"last_ctrl": native["ctrl"][tick-1, setup["actuator_ids"]],
                              "integral": 0.},
    }
    state = initial(packet)
    state["state"][4] = lateral
    return state


def predict(kernel, allocator, setup, state, pulse):
    predictor = kernel.Predictor(kernel.public_setup(setup), state, kernel.PARAMETERS)
    predictor.adapter = allocator(setup)
    predictor.adapter.last = np.asarray(state["last_ctrl"]).copy()
    predictor.adapter.integral = state["integral"]
    states = [predictor.state.copy()]
    controls = []
    for tick in range(len(TIMES) - 1):
        v = SPEED if tick < pulse else 0.
        body, control = predictor.step(v, 0., False)
        states.append(body)
        controls.append(control)
    states, controls = np.asarray(states), np.asarray(controls)
    limits = np.asarray(setup["limits"])
    rates = np.asarray(setup["slew_per_second"]) * .01
    legal = bool(
        np.isfinite(states).all() and np.isfinite(controls).all()
        and np.all(controls >= limits[:, 0] - 1e-10) and np.all(controls <= limits[:, 1] + 1e-10)
        and np.all(abs(np.diff(np.vstack([state["last_ctrl"], controls]), axis=0)) <= rates + 1e-10)
        and np.all(np.max(abs(states[:, 3:6]), axis=0) <= [.13, .03, .16])
        and np.max(np.linalg.norm(states[-50:, 3:5], axis=1)) <= .03
        and np.max(abs(states[-50:, [5, 7]])) <= .03
    )
    return states, controls, legal


def envelope(union, estimate, transverse):
    cells = np.asarray(estimate["outer_state_cells"], dtype=float)
    if transverse:
        cells = cells[(cells[:, 2, 0] <= 0) & (cells[:, 3, 0] >= 0)]
        assert len(cells)
    lo, hi = union.future_cells(cells, TIMES)
    if transverse:
        lo[:, :, 0], hi[:, :, 0] = cells[None, :, 0, 0], cells[None, :, 1, 0]
    assert np.all(lo <= hi)
    return lo, hi


def course(name, scorer, prior, production, kernel, base, tracker, union, pose_values):
    source = BRAKE / name / "BRAKE/drive"
    closure = ROOT / "runs" / f"phase-v2305-{name.lower().replace('_','-')}-brake-20261205-transport/REMOTE_CLOSURE.json"
    assert read(closure)["verified_members"] > 0
    files = [closure]
    files.extend(source / relative for relative in (
        "vehicle/NATIVE_TRACE.npz", "vehicle/SENSORS.json.gz", "vehicle/BODY_COMMANDS.json",
        "vehicle/SETUP.json", "vehicle/CONTACTS.json.gz", "vehicle/INITIAL_STATE.npz",
        "BRAKE_AUDIT.json", "INDEPENDENT_AUDIT.json", "REPLAY.json", "BRANCH_ROOT.json",
    ))
    assert all(read(source / file)["passed"] for file in ("BRAKE_AUDIT.json", "INDEPENDENT_AUDIT.json", "REPLAY.json"))
    setup = read(source / "vehicle/SETUP.json")
    brake_tick = read(source / "BRANCH_ROOT.json")["prefix_native"]
    scans = scorer.load_scans(source / "vehicle/SENSORS.json.gz")
    commands = read(source / "vehicle/BODY_COMMANDS.json")
    with np.load(source / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as data:
        native = {field: data[field] for field in ("qpos", "qvel", "ctrl", "mocap_pos")}
    actor = setup["actor"]
    assert actor["axis_xy"] == [0, 1] and actor["maximum_speed_m_s"] <= SPEED
    assert actor["amplitude_m"] * actor["omega_rad_s"]**2 <= ACCELERATION
    rect, circ = setup["known"]["known_rectangles"], setup["known"]["known_circles"]
    footprint = SimpleNamespace(half=np.array([.44, .375]), center_local=np.zeros(2),
                                rectangles=np.asarray(rect), circles=np.asarray(circ),
                                sensor_points=[], sensor_extra=0., config=SimpleNamespace(lower=-5., upper=5.))
    tracked = tracker.Tracker()
    report = []
    selected = None
    for scan in scans:
        tick = scan["native_tick"]
        relative = tick - brake_tick
        if relative > OFFSETS[-1]:
            break
        rays = scorer.measured_rays(scan)
        if tracked.bounds is None and not tracker.capsule_constraints(rays, rect, circ)[2]:
            continue
        _, estimate = tracked.update_rays(rays, rect, circ, scan["time"])
        if relative not in OFFSETS:
            continue
        rest = native["qvel"][tick-50:tick]
        assert np.max(np.linalg.norm(rest[:, :2], axis=1)) <= .03 and np.max(abs(rest[:, 5])) <= .03
        assert all(row[1:3] == [0, 0] for row in commands[tick-50:tick])
        initial = model_inputs(native, tick, setup, kernel.initial)
        allocator = lambda value: base.Metadata.make(production.Adapter, value)
        hypotheses = {}
        for arm, pulse in (("HOLD", 0), ("RESUME", 100)):
            states, controls, legal = predict(kernel, allocator, setup, initial, pulse)
            static = pose_values(footprint, states[:, :3])
            arm_results = {}
            for mode, transverse in (("general", False), ("transverse", True)):
                lo, hi = envelope(union, estimate, transverse)
                dynamic = prior.dynamic_lower(tracker, footprint, states[:, :3], lo, hi)
                lower = float(np.minimum(static, dynamic).min()) - .002
                # Actor truth is used only for checking the generated forecast.
                phase = actor["omega_rad_s"] * (scan["time"] + TIMES) + actor["phase_rad"]
                truth = np.array(actor["anchor_xy"]) + (
                    actor["amplitude_m"] * np.sin(phase))[:, None] * np.array(actor["axis_xy"])
                miss = float(np.max(np.min(np.max(np.maximum(lo-truth[:, None],
                                                             truth[:, None]-hi), axis=2), axis=1)))
                arm_results[mode] = {
                    "lower_m": lower, "static_lower_m": float(static.min()) - .002,
                    "passes_causal_gate": bool(legal and lower >= kernel.REQUIRED),
                    "evaluator_center_excess_m": miss,
                }
            hypotheses[arm] = arm_results
            if arm == "RESUME" and selected is None and all(
                hypotheses[key]["transverse"]["passes_causal_gate"] for key in ("HOLD", "RESUME")
            ):
                selected = {"native_tick": tick, "post_brake_tick": relative, "hypotheses": hypotheses,
                            "latest_measured_scan_time": scan["time"]}
                output = OUT / f"{name}_RESUME_PREDICTION.npz"
                assert not output.exists()
                np.savez_compressed(output, states=states, ctrl=controls)
                selected["prediction_sha256"] = sha(output)
        report.append({"native_tick": tick, "post_brake_tick": relative, "hypotheses": hypotheses})
    assert len(report) == len(OFFSETS)
    if selected is not None:
        selected["physical_admission"] = all(
            selected["hypotheses"][arm]["transverse"]["evaluator_center_excess_m"] <= 1e-7
            for arm in ("HOLD", "RESUME")
        )
    return {"case": name, "samples": report, "selected": selected,
            "input_sha256": {str(p.relative_to(ROOT)): sha(p) for p in files}}


def main():
    assert os.sched_getaffinity(0) == {2}
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        scorer = load("v2300_causal_inputs", ROOT / "experiments/v2300_crossing_observability/analyze.py")
        prior = load("v2305_brake_geometry", ROOT / "experiments/v2305_crossing_brake/screen.py")
        base = load("v1003_allocator_metadata", ROOT / "experiments/v1003_causal_recovery_execution/predictor.py")
        production = load("v856_actual_allocator", ROOT / "experiments/v856_nav2_foundation/vehicle_control.py")
        kernel = load("v1067_stop_prediction", ROOT / "experiments/v1067_causal_replan_brake_reserve/kernel.py")
        import motion_tracker
        import union_belief
        from exact_footprint import pose_values

        motion_tracker.SPEED = union_belief.SPEED = SPEED
        motion_tracker.ACCEL = union_belief.ACCEL = ACCELERATION
        result = {"physical_steps": 0, "formal_task": False, "threshold_m": kernel.REQUIRED,
                  "courses": [course(f"visible_crossing_{suffix}", scorer, prior, production, kernel, base,
                                     motion_tracker, union_belief, pose_values) for suffix in ("A", "B")]}
        with (OUT / "QUALIFY.json").open("x") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write("\n")
        for row in result["courses"]:
            print(row["case"], row["selected"], flush=True)


if __name__ == "__main__":
    main()
