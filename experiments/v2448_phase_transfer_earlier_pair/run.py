"""Apply the same observed transfer schedule at the earlier final checkpoint."""
import gzip
import json
import os
import sys

import numpy as np

from dispatch import ARMS, CASE, EXP, HERE, OUT as WAVE, PARENT, ROOT, SCREEN, load


schedule = load(EXP / "v2446_a_phase_noise_transfer/continuation.py")
schedule.DECISION = 3750
FINAL_TICK, PULSE = schedule.DECISION, schedule.FINISH
dense, base, ref, STOP = schedule.dense, schedule.base, schedule.ref, schedule.STOP
OUT = None


def scoped(arm):
    global OUT
    assert arm in ARMS
    OUT = WAVE / arm
    dense.entry.OUT = OUT


def execute(vehicle, gate, output, task, audit=None):
    return schedule.execute(vehicle, gate, output, task, OUT, audit)


def rehearsal():
    result = ref.read(SCREEN / "drive/RESULT.json")
    reviewed = next(item for item in result["cases"] if item["arm"] == OUT.name)
    root = next(row for row in reviewed["rows"] if row["native_tick"] == FINAL_TICK)
    expected = next(action for action in root["actions"] if action["pulse_native"] == PULSE)
    fixture = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    source = PARENT / OUT.name / CASE / "NAVIGATE/drive/vehicle"
    setup = ref.read(source / "SETUP.json")
    task = ref.read(OUT / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    commands = ref.read(source / "BODY_COMMANDS.json")
    with gzip.open(source / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks

    class AtFinalDecision(Exception):
        pass

    class Vehicle(fixture.SavedVehicle):
        def step(self, speed, yaw_rate, reverse):
            i = self.count
            if i == FINAL_TICK:
                raise AtFinalDecision
            super().step(speed, yaw_rate, reverse)
            assert np.array_equal(self.adapter.last, self.trace["ctrl"][i, self.actuator_ids])

    records = OUT / "REHEARSAL"
    records.mkdir()
    with locks(), np.load(source / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        source / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial:
        rows = {name: trace[name] for name in ("qpos", "qvel", "ctrl")}
        vehicle = Vehicle(rows, initial["state"], scans, commands, setup)
        vehicle.adapter = exact.exact_adapter(ref, setup)
        try:
            execute(vehicle, dense.Gate(setup), records, task)
        except AtFinalDecision:
            pass
        else:
            raise RuntimeError("The exact transfer rehearsal did not reach its final decision")
    last = json.loads((records / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()[-1])
    assert last["action"] == "FINISH" and last["native"] == FINAL_TICK and last["tracking_fault"] is None
    proof = last["certificate"]
    assert all(proof[key] == value for key, value in expected.items() if not key.startswith("offline_"))
    dense.online.branch.write(OUT / "REHEARSAL_RESULT.json", {
        "passed": True, "exact_prior_commands": vehicle.count, "final_causal_certificate": proof,
        "new_physical_steps": 0,
    })


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    arm, operation = sys.argv[1:]
    scoped(arm)
    for path, digest in ref.read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert dense.online.branch.sha(ROOT / path) == digest, path
    if operation == "preflight":
        rehearsal()
        return
    assert operation == "capture"
    admission = ref.read(OUT / "ADMISSION_READBACK.json")
    assert dense.online.branch.sha(OUT / "REHEARSAL_RESULT.json") == admission["rehearsal_sha256"]
    base.HERE, base.OUT = HERE, OUT
    base.SCOPE = OUT / CASE / "NAVIGATE/drive"
    base.TASKS = OUT / "CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS = PARENT
    base.Gate, base.execute = dense.Gate, execute
    base.main()


if __name__ == "__main__":
    main()
