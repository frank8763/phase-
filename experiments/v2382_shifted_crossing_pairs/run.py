"""Run the two matched policies after a shared, public-strip observation stage."""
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
OUT = ROOT / "runs/v2382_shifted_crossing_pairs"
PARENT = ROOT / "runs/v2381_shifted_crossing_references"
KEY = "visible_crossing_B"
CASES = ("minus30", "plus30")
ARMS = ("SHORT", "LONG")
BOOTSTRAP_CAP = 1800
RENEW = 100
STOP = 2200


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


entry = load("phase_v2382_existing_pair", ROOT / "experiments/v2357_crossing_a_paired_commitment/run.py")
online, ref, base = entry.online, entry.ref, entry.base


def scoped(case):
    assert case in CASES
    entry.OUT = OUT / case
    entry.REFERENCE = PARENT / case / KEY / "REFERENCE/drive"


class Gate(entry.PairedGate):
    last_tick = -1

    def observe(self, scan):
        tick = scan["native_tick"]
        if tick == self.last_tick:
            assert scan == self.last_packet
            return
        assert tick == self.last_tick+5 or self.last_tick == -1 and tick == 0
        self.last_tick = tick
        self.last_packet = scan
        return super().observe(scan)


def bootstrap(vehicle, gate, output):
    """Return the measured departure tick or perform the covered final brake."""
    from adaptive import TIMES

    size = (len(TIMES), 1, 2)
    outer = {"lo": np.broadcast_to([-2.8, -5.], size), "hi": np.broadcast_to([-2.1, 5.], size), "public_strip": True}
    first_track = None
    cover = None
    error = None
    with (output / "BOOTSTRAP.jsonl").open("x", buffering=1) as log:
        while vehicle.count <= BOOTSTRAP_CAP:
            native = vehicle.count
            scan = vehicle.scan()
            try:
                gate.observe(scan)
            except (ValueError, RuntimeError, AssertionError) as exc:
                error = f"{type(exc).__name__}: {exc}"
            origin = None
            if native % RENEW == 0:
                origin = base.current_origin(vehicle)
                hold = gate.try_pulse(origin, 0, outer)[0]
                online.emit(log, {"native_tick": native, "kind": "PUBLIC_HOLD", "certificate": hold})
                if hold["admitted"]:
                    cover = native+len(TIMES)-1
                else:
                    assert cover is not None, "INITIAL_PUBLIC_STRIP_HOLD_REFUSED"
                    error = "PUBLIC_STRIP_RENEWAL_REFUSED"
            if gate.estimate is not None and error is None:
                if first_track is None:
                    first_track = native
                if (native-first_track) % RENEW == 0:
                    forecast = gate.bundle()
                    origin = origin if origin is not None else base.current_origin(vehicle)
                    choice, length, short, hold, _ = online.rules.choose(gate, origin, forecast, 8500-native, True)
                    online.emit(log, {"native_tick": native, "kind": "MEASURED_GATE", "first_track_native": first_track,
                                      "choice": choice, "requested_native": length, "hold": hold, "short": short})
                    if choice == "FORWARD":
                        return native, None
            if native == BOOTSTRAP_CAP or error is not None:
                online.emit(log, {"native_tick": native, "kind": "FINAL_RESERVED_BRAKE", "error": error})
                break
            assert cover is not None and cover >= native+5+STOP
            for _ in range(5):
                vehicle.step(0., 0., False)
    assert cover is not None and cover >= native+STOP
    while vehicle.count < native+STOP:
        if vehicle.count % 5 == 0:
            vehicle.scan()
        vehicle.step(0., 0., False)
    return native, "RESERVED_STOP_EXHAUSTED" if error is None else "BOOTSTRAP_TRACKER_OR_HOLD_FAILURE"


def execute(vehicle, gate, output, task, arm):
    scan = vehicle.scan

    def scan_once():
        if vehicle.sensor_rows and vehicle.sensor_rows[-1]["native_tick"] == vehicle.count:
            return vehicle.sensor_rows[-1]
        return scan()

    vehicle.scan = scan_once
    start, termination = bootstrap(vehicle, gate, output)
    if termination is not None:
        return start, termination
    if arm == "LONG":
        return online.execute(vehicle, gate, output, task)
    return online.rules.execute(vehicle, gate, output, task, base.current_origin, base.PRIOR.drive.pilot.write)


def preflight(case):
    vehicle = entry.REFERENCE / "vehicle"
    observer = ref.read(PARENT / case / "OBSERVATION/drive/RESULT.json")
    with gzip.open(vehicle / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    snapshot = {"actual_reference_first_packet_sha256": entry.fingerprint(scans[0]), "passed": False}
    base.PRIOR.drive.pilot.write(entry.OUT / "PREFLIGHT.json", snapshot)
    tokens = load("phase_v2382_bootstrap_fixture", ROOT / "experiments/v2352_online_entry_trace_validation/screen.py")
    actual = ref.read(vehicle / "BODY_COMMANDS.json")
    setup = ref.read(vehicle / "SETUP.json")
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant, np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        vehicle / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        values = {item: trace[item] for item in ("qpos", "qvel", "ctrl")}
        fixture = tokens.SavedVehicle(values, initial["state"], scans, actual, setup)
        evidence = entry.OUT / "REHEARSAL"
        evidence.mkdir(exist_ok=False)
        depart, termination = bootstrap(fixture, Gate(setup), evidence)
    expected = observer["first_checked_common_short_certificate"]["native_tick"]
    assert termination is None and depart == expected and fixture.count == depart and scans[0]["native_tick"] == 0
    snapshot.update(passed=True, archived_fixture_departure_native=depart, new_physical_steps=0)
    base.PRIOR.drive.pilot.write(entry.OUT / "PREFLIGHT.json", snapshot)


def main():
    assert os.sched_getaffinity(0) == {2}
    case, arm = sys.argv[1:]
    scoped(case)
    source = ref.read(entry.OUT / "SOURCE_READBACK.json")
    assert all(online.branch.sha(ROOT / name) == digest for name, digest in source["files"].items())
    reference = ref.read(entry.OUT / "ACTUAL_REFERENCE_INPUTS.json")
    assert all(online.branch.sha(ROOT / name) == digest for name, digest in reference.items())
    if arm == "preflight":
        preflight(case)
        return
    admission = ref.read(entry.OUT / "ADMISSION_READBACK.json")
    assert all(online.branch.sha(ROOT / name) == digest for name, digest in admission["files"].items())
    if arm == "compare":
        comparator = load("phase_v2382_comparator", HERE / "compare.py")
        comparator.main(sys.modules[__name__], case)
        return
    assert arm in ARMS
    base.HERE, base.OUT = HERE, entry.OUT
    base.SCOPE = entry.OUT / KEY / arm / "drive"
    base.TASKS = entry.OUT / "CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS = PARENT / case
    base.Gate = Gate
    base.execute = lambda vehicle, gate, output, task: execute(vehicle, gate, output, task, arm)
    base.main()


if __name__ == "__main__":
    main()
