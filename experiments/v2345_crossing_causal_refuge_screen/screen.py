"""Compare long analytic commitments on four frozen real states."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2345_crossing_causal_refuge_screen"
TICKS = (3500, 3900)
PULSES = (100, 1600)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ref = load("phase_v2345_reference_source", ROOT / "experiments/v2337_dynamic_reference_certificates/screen.py")
periodic = load("phase_v2345_periodic_bounds", ROOT / "experiments/v2338_periodic_forecast_screen/periodic.py")
from adaptive import GEOMETRY, KERNEL, SPEED, STOP, digest, motion_tracker, pose_values, union_belief


def predict(setup, origin, pulse):
    engine = KERNEL.Predictor(KERNEL.public_setup(setup), origin, KERNEL.PARAMETERS)
    engine.adapter = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, setup)
    engine.adapter.last = np.asarray(origin["last_ctrl"]).copy()
    engine.adapter.integral = origin["integral"]
    states = np.empty((pulse+STOP+1, 8))
    states[0] = engine.state
    ctrl = np.empty((pulse+STOP, len(origin["last_ctrl"])))
    for i in range(len(ctrl)):
        states[i+1], ctrl[i] = engine.step(SPEED if i < pulse else 0., 0., False)
    limits, rates = np.asarray(setup["limits"]), np.asarray(setup["slew_per_second"])*.01
    legal = bool(np.isfinite(states).all() and np.isfinite(ctrl).all()
                 and np.all(ctrl >= limits[:, 0]-1e-10) and np.all(ctrl <= limits[:, 1]+1e-10)
                 and np.all(abs(np.diff(np.vstack([origin["last_ctrl"], ctrl]), axis=0)) <= rates+1e-10)
                 and np.all(np.max(abs(states[:, 3:6]), axis=0) <= [.13, .03, .16])
                 and np.max(np.linalg.norm(states[-50:, 3:5], axis=1)) <= .03
                 and np.max(abs(states[-50:, [5, 7]])) <= .03)
    return states, ctrl, legal


def outer(cells, time, history, start):
    lo, hi = union_belief.future_cells(cells, time)
    lo[:, :, 0], hi[:, :, 0] = cells[None, :, 0, 0], cells[None, :, 1, 0]
    answer = {"bounded_speed_acceleration": (lo, hi)}
    bound = periodic.bounds(history[-16:], start+time)
    if bound is not None:
        lower, upper = lo.min(axis=1), hi.max(axis=1)
        lower[:, 1] = np.maximum(lower[:, 1], bound[0])
        upper[:, 1] = np.minimum(upper[:, 1], bound[1])
        if np.all(lower <= upper):
            answer["declared_periodic"] = (lower[:, None, :], upper[:, None, :])
    return answer


def evaluate(gate, origin, history, tick, start, actor_trace):
    checks = []
    for pulse in PULSES:
        states, controls, legal = predict(gate.setup, origin, pulse)
        offsets = np.arange(len(states))*.01
        cells = np.asarray(gate.estimate["outer_state_cells"])
        fields = outer(cells, offsets, history, start)
        static = pose_values(gate.footprint, states[:, :3])
        truth = actor_trace[tick-1:tick-1+len(states)]
        assert len(truth) == len(states)
        results = {}
        for name, (lo, hi) in fields.items():
            lower = GEOMETRY.dynamic_lower(motion_tracker, gate.footprint, states[:, :3], lo, hi)
            excess = np.min(np.max(np.maximum(lo-truth[:, None, :], truth[:, None, :]-hi), axis=2), axis=1)
            dynamic_m = float(lower.min()-.002)
            static_m = float(static.min()-.002)
            coverage = max(0., float(excess.max()))
            results[name] = {"clearance_admitted": legal and min(dynamic_m, static_m) >= KERNEL.REQUIRED,
                             "dynamic_m": dynamic_m, "static_m": static_m, "actor_coverage_excess_m": coverage,
                             "truth_samples_outside": int(np.count_nonzero(excess > 1e-7)),
                             "qualified": legal and min(dynamic_m, static_m) >= KERNEL.REQUIRED and coverage <= 1e-7}
        checks.append({"pulse_native": pulse, "stop_native": STOP, "legal_and_settled": legal,
                       "rollout_state_sha256": digest(states), "rollout_ctrl_sha256": digest(controls),
                       "periodic_model_available": "declared_periodic" in fields,
                       "forecast_variants": results})
    return {"native_tick": tick, "causal_history_samples": len(history), "checks": checks}


def sample(batch):
    scope = ROOT / "runs" / batch / "visible_crossing_B/REFERENCE/drive"
    setup = ref.read(scope / "vehicle/SETUP.json")
    assert all(ref.read(scope / f"{name}.json")["passed"] for name in ("REPLAY", "INDEPENDENT_AUDIT", "ACTOR_AUDIT"))
    with gzip.open(scope / "vehicle/SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    commands = ref.read(scope / "vehicle/BODY_COMMANDS.json")
    gate = ref.GATES["RP-CCR-AXIS"](setup)
    allocator = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, gate.setup)
    history, rows = [], []
    index = 0
    with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        q, v = trace["qpos"], trace["qvel"]
        ctrl = trace["ctrl"][:, setup["actuator_ids"]]
        actor_trace = trace["mocap_pos"][:, 0, :2]
        for scan in scans:
            tick = scan["native_tick"]
            if tick > TICKS[-1]:
                break
            gate.observe(scan)
            if tick % 250 == 0 and gate.estimate is not None:
                cells = np.asarray(gate.estimate["outer_state_cells"])
                history.append((scan["time"], cells[:, 0, 1].min(), cells[:, 1, 1].max()))
            if tick not in TICKS:
                continue
            while index < tick:
                computed = allocator.compute(*commands[index][1:])
                assert np.max(abs(computed-ctrl[index])) <= 1e-8, index
                index += 1
            origin = ref.origin_module.physical_origin(q[tick-1], v[tick-1], allocator)
            rows.append(evaluate(gate, origin, history, tick, scan["time"], actor_trace))
    assert tuple(row["native_tick"] for row in rows) == TICKS
    return rows


def main():
    assert os.sched_getaffinity(0) == {2}
    proof = ref.read(OUT / "SOURCE_READBACK.json")
    for path, expected in proof["files"].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == expected, path
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = {phase: sample(batch) for phase, batch in ref.SCOPES.items()}
    prior = ref.read(ROOT / "runs/v2337_dynamic_reference_certificates/drive/RESULT.json")["reference_certificates"]
    for phase, rows in result.items():
        check = rows[0]["checks"][0]
        packet = next(row for row in prior[phase]["certified_samples"] if row["native_tick"] == rows[0]["native_tick"])
        old = next(row for row in packet["methods"]["RP-CCR-AXIS"]["certificates"] if row["native"] == 100)
        assert check["rollout_state_sha256"] == old["prediction_states_sha256"]
        assert check["rollout_ctrl_sha256"] == old["prediction_actuator_sha256"]
        old_values = check["forecast_variants"]["bounded_speed_acceleration"]
        assert abs(old_values["dynamic_m"] - old["dynamic_minimum_raw_m"]) < 1e-12
        assert abs(old_values["static_m"] - old["static_minimum_raw_m"]) < 1e-12
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"new_physical_steps": 0, "forecast_floor_m": KERNEL.REQUIRED, "phases": result},
                  stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
