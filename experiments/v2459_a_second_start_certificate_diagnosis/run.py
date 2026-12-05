"""Expose the differing initial certificate fields on the archived V2456 arms."""
import gzip
import importlib.util
import json
import os
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = EXP / "v2458_a_second_start_audit_recovery"
sys.path.insert(0, str(PRIOR))
import dispatch


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    policy = dispatch.load(EXP / "v2443_second_a_paired_navigation/run.py")
    fixture = dispatch.load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = dispatch.load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    locks = dispatch.load(EXP / "v2323_global_static_pair/dispatch.py").locks
    details = {}
    with locks():
        proof = policy.ref.read(RUNS / "v2458_a_second_start_audit_recovery/SOURCE_READBACK.json")
        assert all(policy.dense.online.branch.sha(ROOT / name) == digest for name, digest in proof["files"].items())
        for arm in dispatch.ARMS:
            directory = dispatch.CELL / arm
            files = directory / dispatch.CASE / "NAVIGATE/drive/vehicle"
            setup = policy.ref.read(files / "SETUP.json")
            known = policy.ref.read(directory / "INITIAL_CERTIFICATE.json")
            with gzip.open(files / "SENSORS.json.gz", "rt") as stream:
                packets = json.load(stream)
            with np.load(files / "NATIVE_TRACE.npz", allow_pickle=False) as archive, np.load(
                files / "INITIAL_STATE.npz", allow_pickle=False
            ) as initial:
                trace = {key: archive[key] for key in ("qpos", "qvel", "ctrl")}
                source = fixture.SavedVehicle(trace, initial["state"], packets, [], setup)
            gate = policy.dense.Gate(setup)
            gate.observe(source.scan())
            policy.dense.online.branch.PULSE = 250 if arm == "active" else 0
            source.adapter = exact.exact_adapter(policy.ref, setup)
            root = policy.base.current_origin(source)
            observed = policy.dense.base_certificate(gate, root, packets[0]["time"])[0]
            details[arm] = {
                "matches": observed == known, "different": {key: [known[key], observed[key]] for key in known
                                                             if known[key] != observed[key]},
                "controller_memory": source.adapter.last.tolist(), "body": source.body(),
                "saved_first_packet_matches_reference": gate.last_tick == 0,
            }
    (OUT / "drive").mkdir()
    policy.dense.online.branch.write(OUT / "drive/RESULT.json", {
        "details": details, "new_physical_steps": 0, "new_formal_tasks": 0,
    })
    print(json.dumps(details))


if __name__ == "__main__":
    main()
