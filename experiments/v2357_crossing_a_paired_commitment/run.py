"""Matched online short and long commitments, plus a shared recorded-root gate."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2357_crossing_a_paired_commitment"
PARENT = ROOT / "runs/v2356_crossing_a_visible_reference"
REFERENCE = PARENT / "visible_crossing_A/REFERENCE/drive"
sys.path.insert(0, str(ROOT / "experiments/v2331_dynamic_axis_ablation"))
spec = importlib.util.spec_from_file_location("phase_v2357_online", ROOT / "experiments/v2351_online_causal_refuge/run.py")
online = importlib.util.module_from_spec(spec)
spec.loader.exec_module(online)
ref = online.branch.screen.ref
base = online.base


def fingerprint(packet):
    return hashlib.sha256(json.dumps(packet, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def preflight():
    for name in ("REPLAY", "INDEPENDENT_AUDIT", "ACTOR_AUDIT"):
        assert ref.read(REFERENCE / f"{name}.json")["passed"]
    assert ref.read(REFERENCE / "RESULT.json")["development_pose_arrival"]
    setup = ref.read(REFERENCE / "vehicle/SETUP.json")
    with gzip.open(REFERENCE / "vehicle/SENSORS.json.gz", "rt") as stream:
        first = json.load(stream)[0]
    assert first["native_tick"] == 0
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant, np.load(REFERENCE / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as initial, np.load(
        REFERENCE / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
    ) as native:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        gate = ref.GATES["RP-CCR-AXIS"](setup)
        allocator = ref.BASE.Metadata.make(ref.PRODUCTION.Adapter, gate.setup)
        nq, nv = native["qpos"].shape[1], native["qvel"].shape[1]
        q, v = initial["state"][1:1+nq], initial["state"][1+nq:1+nq+nv]
        origin = ref.origin_module.physical_origin(q, v, allocator)
        gate.observe(first)
        forecast = gate.bundle()
        hold = gate.try_pulse(origin, 0, forecast)[0]
        short = [gate.try_pulse(origin, pulse, forecast)[0] for pulse in (100, 50, 25, 5)]
    online.branch.write(OUT / "PREFLIGHT.json", {"passed": hold["admitted"] and any(item["admitted"] for item in short),
        "actual_reference_first_packet_sha256": fingerprint(first), "actual_reference_model_sha256": setup["model_sha256"],
        "causal_track_available": forecast is not None, "hold": hold, "short": short, "new_physical_steps": 0})


class PairedGate(ref.GATES["RP-CCR-AXIS"]):
    def observe(self, scan):
        if scan["native_tick"] == 0:
            proof = ref.read(OUT / "PREFLIGHT.json")
            assert proof["actual_reference_first_packet_sha256"] == fingerprint(scan)
        return super().observe(scan)


def main():
    assert os.sched_getaffinity(0) == {2}
    arm, = sys.argv[1:]
    proof = ref.read(OUT / "SOURCE_READBACK.json")
    assert all(online.branch.sha(ROOT / name) == value for name, value in proof["files"].items())
    if arm == "preflight":
        preflight()
        return
    assert arm in {"SHORT", "LONG"}
    pair = ref.read(OUT / "PAIR_READBACK.json")
    assert all(online.branch.sha(ROOT / name) == value for name, value in pair["files"].items())
    base.HERE, base.OUT = HERE, OUT
    base.SCOPE = OUT / "visible_crossing_A" / arm / "drive"
    base.TASKS = OUT / "CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS = PARENT
    base.Gate = PairedGate

    def short(vehicle, gate, output, task):
        return online.rules.execute(vehicle, gate, output, task, base.current_origin, base.PRIOR.drive.pilot.write)

    base.execute = online.execute if arm == "LONG" else short
    base.main()


if __name__ == "__main__":
    main()
