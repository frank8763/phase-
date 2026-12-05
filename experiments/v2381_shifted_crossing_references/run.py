"""Verify the no-track public hold and actual preregistered observation histories."""
import fcntl
import gzip
import importlib.util
import json
import os
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2381_shifted_crossing_references"
KEY = "visible_crossing_B"
ORIGINAL = ROOT / "runs/v2332_dynamic_alternate_phase" / KEY / "REFERENCE/drive/vehicle"
STRIP = [-2.8, -2.1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def measured_origin(ref, vehicle):
    with np.load(vehicle / "INITIAL_STATE.npz", allow_pickle=False) as initial, np.load(
        vehicle / "NATIVE_TRACE.npz", allow_pickle=False
    ) as native:
        nq, nv = native["qpos"].shape[1], native["qvel"].shape[1]
        q, v = initial["state"][1:1+nq], initial["state"][1+nq:1+nq+nv]
    setup = ref.read(vehicle / "SETUP.json")
    gate = ref.GATES["RP-CCR-AXIS"](setup)
    allocator = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, gate.setup)
    return setup, gate, ref.origin_module.physical_origin(q, v, allocator)


def public_hold(ref, gate, origin):
    from adaptive import TIMES

    size = (len(TIMES), 1, 2)
    lo = np.broadcast_to([STRIP[0], -5.], size)
    hi = np.broadcast_to([STRIP[1], 5.], size)
    receipt, _ = gate.try_pulse(origin, 0, {"lo": lo, "hi": hi})
    return receipt


def observe_wait(ref, scope, task):
    vehicle = scope / "vehicle"
    setup, gate, first_origin = measured_origin(ref, vehicle)
    assert public_hold(ref, gate, first_origin)["admitted"]
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    wait = round(task["oracle_wait_s"] / setup["dt"])
    assert ref.read(scope / "ACTOR_AUDIT.json")["oracle_wait_ticks"] == wait
    packets = [packet for packet in scans if packet["native_tick"] <= wait]
    assert packets[0]["native_tick"] == 0
    first_track = None
    first_short = None
    failure = None
    allocator = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, gate.setup)
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as data:
        qpos, qvel, ctrl = (data[name] for name in ("qpos", "qvel", "ctrl"))
        for packet in packets:
            tick = packet["native_tick"]
            try:
                gate.observe(packet)
            except (AssertionError, RuntimeError, ValueError) as exc:
                failure = {"native_tick": tick, "error": f"{type(exc).__name__}: {exc}"}
                break
            if gate.estimate is None:
                continue
            if first_track is None:
                first_track = tick
            if (tick-first_track) % 100 != 0:
                continue
            forecast = gate.bundle()
            if tick:
                allocator.last = ctrl[tick-1, setup["actuator_ids"]]
                origin = ref.origin_module.physical_origin(qpos[tick-1], qvel[tick-1], allocator)
            else:
                origin = first_origin
            hold = gate.try_pulse(origin, 0, forecast)[0]
            short = [gate.try_pulse(origin, count, forecast)[0] for count in (100, 50, 25, 5)]
            if hold["admitted"] and any(item["admitted"] for item in short):
                first_short = {"native_tick": tick, "hold": hold, "short": short}
                break
    return {"actual_reference_wait_native": wait, "first_causal_track_native": first_track,
            "first_checked_common_short_certificate": first_short, "tracker_failure_before_certificate": failure,
            "actual_first_actor_evaluation": ref.read(scope / "ACTOR_AUDIT.json")["first_actor_detection"],
            "no_new_physical_steps_in_readout": True, "actor_truth_not_used_by_tracker_or_predictor": True}


def main():
    assert os.sched_getaffinity(0) == {2}
    condition, stage = sys.argv[1:]
    if stage == "reference":
        oracle = load("phase_v2381_reference", ROOT / "experiments/v2299_visible_crossing_reference/run.py")
        oracle.OUT = OUT / condition
        sys.argv[1:] = [KEY]
        oracle.main()
        return
    pair = load("phase_v2381_certification", ROOT / "experiments/v2357_crossing_a_paired_commitment/run.py")
    ref = pair.ref
    proof = ref.read(OUT / "SOURCE_READBACK.json")
    assert all(pair.online.branch.sha(ROOT / name) == digest for name, digest in proof["files"].items())
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if stage == "preflight":
            setup, gate, origin = measured_origin(ref, ORIGINAL)
            hold = public_hold(ref, gate, origin)
            pair.online.branch.write(OUT / "PREFLIGHT.json", {"passed": hold["admitted"], "basis": "whole published strip",
                "source_model_sha256": setup["model_sha256"], "hold": hold, "new_physical_steps": 0})
            assert hold["admitted"]
        elif stage == "observation":
            case = OUT / condition
            task = ref.read(case / "TASKS.json")["tasks"][KEY]
            result = observe_wait(ref, case / KEY / "REFERENCE/drive", task)
            pair.online.branch.write(case / "OBSERVATION/drive/RESULT.json", result)
        else:
            raise ValueError(stage)


if __name__ == "__main__":
    main()
