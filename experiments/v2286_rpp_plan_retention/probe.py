"""Replay the fixed V2285 prefix or compare both RPP plan bindings."""
import argparse
import fcntl
import gzip
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

from build import BINARY, OUT, ROOT, sha

sys.path.insert(0, str(ROOT / "experiments/v2284_rpp_refusal_analysis"))
from diagnose import body, frame_call, pilot

V2285 = ROOT / "runs/v2285_rpp_brake_reobserve"
DRIVE = V2285 / "drive"
DATA = DRIVE / "vehicle"
ORIGINAL = ROOT / "runs/v2283_rpp_parameter_binding/libphase_rpp_sync_registered.so"


def plan_probe():
    route = json.loads((pilot.OUT / "PUBLIC_ROUTE.json").read_text())
    goal = pilot.task_definition()["goal_xy"]
    with (DRIVE / "DECISIONS.jsonl").open() as journal:
        rows = [json.loads(line) for line in journal]
    restart = max(row["native_tick"] for row in rows if row.get("resumes_after_braking"))
    saved = [row["receipt"] for row in rows if row["native_tick"] >= restart]
    failure = json.loads((DRIVE / "FAILURE.json").read_text())
    assert failure["error"] == "RPP_COMMAND_OUTSIDE_DECLARED_FORWARD_DOMAIN"
    tick = failure["actual_native"]
    assert saved[-1]["native_tick"] == tick - 5 and len(saved) == (tick - restart) // 5
    with gzip.open(DATA / "SENSORS.json.gz", "rt") as stream:
        last = json.load(stream)[-1]
    with np.load(DATA / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        state = body(trace["qpos"][-1], trace["qvel"][-1])
        assert trace["time"][-1] == last["time"]
    assert last["native_tick"] == tick == 3765 and state[:2] == last["xy"]
    scan = {key: last[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")}

    variants = {}
    for name, library in (("original", ORIGINAL), ("retained", BINARY)):
        pilot.BRIDGE = library
        solver = pilot.Solver(route["path"])
        try:
            early = None
            for row in saved:
                response = frame_call(solver, row["body"], row["scan"], goal,
                                      saved=row if name == "original" else None)
                if response["status"]:
                    early = {"tick": row["native_tick"], **response}
                    break
            response = early if early else {"tick": tick, **frame_call(solver, state, scan, goal)}
            variants[name] = {"bridge_sha256": sha(library), **response}
        finally:
            solver.close()
    original, retained = variants["original"], variants["retained"]
    measured_output = [-0.1, -0.022342066365691814]
    assert original["tick"] == tick and original["status"] == 0
    assert np.allclose(original["command"], measured_output, atol=1e-12, rtol=0)
    passed = False
    if retained["status"] == 0 and retained["tick"] == tick:
        v, w = retained["command"]
        passed = 0.005 <= v <= 0.1 and abs(w) <= v / 1.32 + 1e-12
        assert retained["costmap_sha256"] == original["costmap_sha256"]
    return {"passed": passed, "first_replayed_query": restart, "prefix_queries": len(saved),
            "failure_tick": tick, "variants": variants, "physics_steps": 0}


def numerical_replay():
    import mujoco as mj

    sys.path[:0] = [str(ROOT / "experiments/v855_renewal_worker"), str(pilot.OLD),
                    str(ROOT / "runtime/mk-mini/experiments/phase_rpccr_p0b76_online_gate_v1")]
    from dynamic_scene import Motion
    from dynamic_contact import GeometryCatalog
    from qualify_capability import replay_capability

    setup = json.loads((DATA / "SETUP.json").read_text())
    assert sha(DATA / "scene_model.mjb") == setup["model_sha256"]
    model = mj.MjModel.from_binary_path(str(DATA / "scene_model.mjb"))
    with np.load(DATA / "INITIAL_STATE.npz", allow_pickle=False) as raw:
        initial = raw["state"]
    with gzip.open(DATA / "CONTACTS.json.gz", "rt") as stream:
        contacts = [[tuple(entry) for entry in row] for row in json.load(stream)]
    with np.load(DATA / "NATIVE_TRACE.npz", allow_pickle=False) as raw:
        traces = {key: raw[key] for key in raw.files}
    n = len(traces["time"])
    assert n == 3765 and len(contacts) == n + 1
    rows = [{key: array[i] for key, array in traces.items()} for i in range(n)]
    record = SimpleNamespace(m=model, initial=initial, spec=mj.mjtState.mjSTATE_INTEGRATION,
                             native=mj.mj_step, actor=Motion(setup["actor"]),
                             catalog=GeometryCatalog(model, mj, DATA / "PATCHED_ASSEMBLY.xml"),
                             rows=rows, contacts=contacts)
    proof = replay_capability(record)
    proof.update(actual_native=n, stop_native=0, complete_run_audit=False,
                 minimum_recorded_clearance_m=float(traces["clearance"].min()),
                 goal_distance_m=math.dist(traces["qpos"][-1, :2], setup["case"]["goal_xy"]))
    return proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("probe", "replay"))
    stage = parser.parse_args().stage
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = plan_probe() if stage == "probe" else numerical_replay()
        with (OUT / f"{stage.upper()}.json").open("x") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
        print(json.dumps(result))
        return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
