"""Capture a new native-zero packet and run the qualified Phase arms."""
import json
import os
import sys

from dispatch import ARMS, CASE, EXP, HERE, OUT as WAVE, ROOT, load
from continuation import dense, base, ref, STOP
from continuation import execute as follow_schedule


OUT = None


def scoped(arm):
    global OUT
    assert arm in ARMS
    OUT = WAVE / arm
    dense.entry.OUT = OUT


def execute(vehicle, gate, output, task, audit=None):
    return follow_schedule(vehicle, gate, output, task, OUT, audit)


def checked(path):
    proof = ref.read(path)
    for name, digest in proof["files"].items():
        assert dense.online.branch.sha(ROOT / name) == digest, name


def measure():
    checked(WAVE / "SOURCE_READBACK.json")
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    task = ref.read(WAVE / "TASKS.json")["tasks"][CASE]
    assert task["seed"] == 10060105 and task["stop_native"] == STOP
    scope = WAVE / CASE / "REFERENCE/drive"
    scope.mkdir(parents=True)
    with locks():
        scene = base.PRIOR.bind_scene(task)
        vehicle = base.PRIOR.drive.pilot.create_vehicle(scope, task)
        assert type(vehicle.actor) is scene.Actor and vehicle.count == vehicle.d.time == 0
        setup = ref.read(vehicle.out / "SETUP.json")
        measured = vehicle.scan()
        assert measured["native_tick"] == 0 and measured["time"] == 0
        gate = ref.GATES["RP-CCR-AXIS"](setup)
        tracker_error = None
        try:
            gate.observe(measured)
        except (AssertionError, RuntimeError, ValueError) as error:
            tracker_error = f"{type(error).__name__}: {error}"
        proofs = {}
        if tracker_error is None and gate.estimate is not None:
            origin = base.current_origin(vehicle)
            for pulse in (0, 250):
                dense.online.branch.PULSE = pulse
                proof, poses, _, _ = dense.base_certificate(gate, origin, measured["time"])
                assert len(poses) == pulse+STOP+1 and proof["stop_native"] == STOP
                proofs[str(pulse)] = proof
        result = vehicle.finish()
        assert result["actual_native"] == result["fully_recorded_native"] == 0
        assert result["bad_contacts"] == 0
    dense.online.branch.write(scope / "RESULT.json", {
        "new_physical_steps": 0, "acquired_actual_native_zero_packet": True,
        "actual_reference_first_packet_sha256": dense.entry.fingerprint(measured),
        "model_sha256": setup["model_sha256"], "tracked": gate.estimate is not None,
        "tracker_error": tracker_error, "initial_certificates": proofs,
    })


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    arm, stage = sys.argv[1:]
    if arm == "entry":
        assert stage == "measure"
        measure()
        return
    assert stage == "capture"
    scoped(arm)
    checked(OUT / "ADMISSION_READBACK.json")
    base.HERE, base.OUT = HERE, OUT
    base.SCOPE = OUT / CASE / "NAVIGATE/drive"
    base.TASKS = OUT / "CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS = WAVE
    base.Gate, base.execute = dense.Gate, execute
    base.main()


if __name__ == "__main__":
    main()
