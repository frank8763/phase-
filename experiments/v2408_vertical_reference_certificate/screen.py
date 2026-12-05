"""Map the predictive supervisor onto both arrived vertical reference traces."""
import fcntl
import hashlib
import importlib.util
import json
import math
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / "v2408_vertical_reference_certificate"
sys.path.insert(0, str(ROOT / "experiments/v855_renewal_worker"))
ALIGNED = RUNS / "v2397_vertical_source_continuation"
REFERENCES = {
    "north_south_full_pose": RUNS / "v2396_vertical_static_dispatch",
    "south_north_full_pose": ALIGNED,
}


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path):
    return json.loads(path.read_text())


def origin(row, q, qv, actuator, stamp):
    _, _, yaw, _, _ = row["body"]
    return {
        "native_tick": row["native_tick"], "body": row["body"],
        "sim_time": stamp, "sent_at": stamp, "body_measured_at": stamp,
        "dynamic_discovered": False,
        "lateral_m_s": float(-qv[0]*math.sin(yaw) + qv[1]*math.cos(yaw)),
        "steering": {"position": q[[7, 9]].tolist(), "velocity": qv[[6, 8]].tolist(),
                     "native_tick": row["native_tick"], "measured_at": stamp},
        "controller_memory": {"last_ctrl": actuator.last.tolist(), "integral": float(actuator.integral)},
    }


def candidate_bank(solver, gate, packet, command, nominal):
    if nominal["accepted"]:
        return {"original_bank_accepts": True, "fixed_grid": None}
    trials = [nominal]
    for alternative in solver.bank.options(*command)[1:]:
        proof = gate.prove(packet, *alternative)
        trials.append(proof)
        if proof["accepted"]:
            return {"original_bank_accepts": True, "original_trials": trials, "fixed_grid": None}
    cells = solver.grid(gate, packet)
    best = solver.choose(cells, command[1])
    return {"original_bank_accepts": False, "original_trials": trials, "fixed_grid": {
        "admitted_count": sum(cell["accepted"] for cell in cells), "selection": best,
    }}


def screen(solver, witness, allocator, direction, saved):
    drive = saved / direction / "REFERENCE/drive"
    vehicle = drive / "vehicle"
    result = read(drive / "RESULT.json")
    assert result["development_pose_arrival"] and result["stop_native"] == 2200 and result["final_stop_complete"]
    assert all(read(drive / f"{name}.json")["passed"] for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRACE_AUDIT"))
    commands = read(vehicle / "BODY_COMMANDS.json")
    decisions = [json.loads(row) for row in (drive / "DECISIONS.jsonl").read_text().splitlines()]
    assert [row["native_tick"] for row in decisions] == list(range(0, result["normal_native"], 5))
    assert len(commands) == result["actual_native"]
    setup = read(vehicle / "SETUP.json")
    fixed = solver.aligned.fixed
    gate = fixed.ProductionGate(setup)
    actuator = allocator.exact_adapter(SimpleNamespace(PRODUCTION=fixed.production), setup)
    trace_path = vehicle / "NATIVE_TRACE.npz"
    result_rows = []
    probes = []
    roots = []
    with np.load(trace_path, allow_pickle=False) as trace, np.load(vehicle / "INITIAL_STATE.npz", allow_pickle=False) as initial:
        qpos, qvel = trace["qpos"], trace["qvel"]
        clock, actual = trace["time"], trace["ctrl"][:, setup["actuator_ids"]]
        first = initial["state"]
        nq, nv = qpos.shape[1], qvel.shape[1]
        start_q, start_v = first[1:1+nq], first[1+nq:1+nq+nv]
        for row in decisions:
            native = row["native_tick"]
            assert row["kind"] == "APPLY"
            assert all(req[1:3] == row["command"] for req in commands[native:native+5])
            q, v, stamp = (qpos[native-1], qvel[native-1], float(clock[native-1])) if native else (start_q, start_v, 0.)
            assert np.array_equal(q[:2], row["body"][:2])
            packet = origin(row, q, v, actuator, stamp)
            nominal = gate.prove(packet, *row["command"])
            alternatives = candidate_bank(solver, gate, packet, row["command"], nominal)
            result_rows.append({"native": native, "xy": row["body"][:2], "yaw_rad": row["body"][2],
                                "nominal": nominal, **alternatives})
            roots.append(packet)
            for i in range(native, native+5):
                assert np.array_equal(actuator.compute(*commands[i][1:]), actual[i]), i
        braking = result["normal_native"]
        q, v, stamp = qpos[braking-1], qvel[braking-1], float(clock[braking-1])
        yaw = math.atan2(2*(q[3]*q[6]+q[4]*q[5]), 1-2*(q[5]**2+q[6]**2))
        body = [*q[:2], yaw, v[0]*math.cos(yaw)+v[1]*math.sin(yaw), v[5]]
        stop_packet = origin({"native_tick": braking, "body": body}, q, v, actuator, stamp)
        stop = gate.prove(stop_packet, 0., 0.)
        for i in range(braking, len(commands)):
            assert commands[i][1:3] == [0., 0.]
            assert np.array_equal(actuator.compute(*commands[i][1:]), actual[i]), i

    first_reject = next((i for i, row in enumerate(result_rows) if not row["nominal"]["accepted"]), None)
    minimum = min(range(len(result_rows)), key=lambda i: min(
        result_rows[i]["nominal"]["motion_lower_m"], result_rows[i]["nominal"]["stop_2200_lower_m"]))
    for idx in dict.fromkeys((first_reject, minimum)):
        if idx is not None:
            row = result_rows[idx]
            if row["nominal"]["legal_predicted_states_controls"]:
                probes.append({"native": row["native"],
                               **witness.qualify_witness(fixed, gate, roots[idx], row["nominal"])})
    original_refusals = [r for r in result_rows if not r["original_bank_accepts"]]
    grid_refusals = [r for r in original_refusals if r["fixed_grid"]["admitted_count"] == 0]
    return {"direction": direction, "measured_arrival_m": result["goal_distance_m"],
            "matched_physical_actuator_rows": len(commands),
            "nominal_refusal_count": sum(not row["nominal"]["accepted"] for row in result_rows),
            "original_bank_refusal_count": len(original_refusals),
            "expanded_grid_refusal_count": len(grid_refusals),
            "first_nominal_refusal": result_rows[first_reject] if first_reject is not None else None,
            "first_original_bank_refusal": original_refusals[0] if original_refusals else None,
            "first_expanded_grid_refusal": grid_refusals[0] if grid_refusals else None,
            "minimum_nominal_margin": result_rows[minimum], "terminal_stop": stop,
            "independent_prediction_witnesses": probes, "sampled_reference_roots": result_rows}


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    proof = read(OUT / "SOURCE_READBACK.json")
    assert all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected
               for name, expected in proof["files"].items())
    exp = ROOT / "experiments"
    solver = load(exp / "v2400_vertical_common_grid/run.py")
    witness = load(exp / "v2398_vertical_refusal_diagnostic/screen.py")
    actuator = load(exp / "v2385_shifted_certificates_attribution/screen.py")
    solver.aligned.fixed.OUT = ALIGNED
    with (RUNS / "v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        RUNS / "v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        results = [screen(solver, witness, actuator, direction, path) for direction, path in REFERENCES.items()]
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"cases": results, "new_physical_steps": 0, "new_formal_tasks": 0},
                  stream, allow_nan=False, separators=(",", ":"))
        stream.write("\n")


if __name__ == "__main__":
    main()
