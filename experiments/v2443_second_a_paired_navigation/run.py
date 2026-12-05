"""Transfer the live full-ray final commitment to the second A start."""
import gzip
import json
import os
import sys

import numpy as np

from dispatch import CASE, EXP, HERE, OUT as WAVE, PARENT, REFERENCE, ROOT, SCREEN, load


policy = load(EXP / "v2439_a_causal_paired_navigation/run.py")
dense, ref, base, STOP = policy.dense, policy.ref, policy.base, policy.STOP
CHECK, PULSE, EARLY, RENEW = 3000, 3400, 250, 250
OUT = None


def scoped(arm):
    global OUT
    assert arm in ("stationary", "active")
    OUT = WAVE / arm
    dense.entry.OUT = OUT


def own_reference(arm):
    return (PARENT / CASE / "PEEK/drive" if arm == "active" else REFERENCE / CASE / "REFERENCE/drive")


def execute(vehicle, gate, output, task, audit=None):
    assert task["task_id"] == CASE and task["stop_native"] == STOP and CHECK+PULSE <= task["normal_native_cap"]
    initially = EARLY if OUT.name == "active" else 0
    known_initial = ref.read(OUT / "INITIAL_CERTIFICATE.json")
    history = []
    online = dense.online
    with (output / "ACTIVE_OBSERVATION.jsonl").open("x", buffering=1) as journal:
        error = None

        def log(action, root, proof, used):
            journal.write(json.dumps({"action": action, "native": root, "certificate": proof,
                                      "used": used, "tracking_fault": error}, allow_nan=False)+"\n")

        def scan():
            nonlocal error
            rows = vehicle.sensor_rows
            scan_row = rows[-1] if rows and rows[-1]["native_tick"] == vehicle.count else vehicle.scan()
            if error is None:
                try:
                    gate.observe(scan_row)
                    if vehicle.count <= CHECK and vehicle.count == len(history)*5:
                        bounds = [-5., 5.]
                        if gate.estimate is not None:
                            cells = np.asarray(gate.estimate["outer_state_cells"])
                            bounds = [float(cells[:, 0, 1].min()), float(cells[:, 1, 1].max())]
                        history.append(({key: scan_row[key] for key in ("xy", "yaw", "time", "ranges")}, bounds))
                except (AssertionError, ValueError, RuntimeError) as fault:
                    error = f"{type(fault).__name__}: {fault}"
            return scan_row

        def forecast(pulse, finish=False):
            scan_row = scan()
            if error is not None:
                return None
            online.branch.PULSE = pulse
            predicted = dense.base_certificate(gate, base.current_origin(vehicle), scan_row["time"])
            assert len(predicted[1]) == pulse+STOP+1 and predicted[0]["stop_native"] == STOP
            if finish:
                assert len(history) == CHECK//5+1
                window = online.rules.SETTLED_WINDOW
                settled = bool(online.rules.settled([row["qvel"] for row in vehicle.rows[-window:]]))
                predicted = policy.refined_forecast(gate, task, history, scan_row["time"], predicted, settled)
            return vehicle.count, *predicted

        def perform(end, speed, reserve):
            start, proof, poses, lo, hi = reserve
            assert start <= vehicle.count < end <= start+len(poses)-1
            if audit is not None:
                audit(vehicle.count, end, start, proof, poses, lo, hi)
            while vehicle.count < end:
                if vehicle.count % 5 == 0:
                    scan()
                vehicle.step(speed, 0., False)

        kept = forecast(initially)
        assert kept is not None and kept[1]["admitted"] and kept[1] == known_initial
        log("INITIAL", 0, kept[1], True)
        keep_root = initially
        perform(RENEW, online.rules.SPEED if initially else 0., kept)
        for tick in range(RENEW, CHECK+1, RENEW):
            fresh = forecast(0)
            passes = fresh is not None and fresh[1]["admitted"]
            log("HOLD", tick, fresh[1] if fresh else None, passes)
            if not passes:
                perform(keep_root+STOP, 0., kept)
                return keep_root, "OBSERVATION_RENEWAL_REFUSED"
            kept, keep_root = fresh, tick
            if tick < CHECK:
                perform(tick+RENEW, 0., kept)
        try:
            final = forecast(PULSE, finish=True)
        except Exception as fault:
            error = f"{type(fault).__name__}: {fault}"
            final = None
        passed = final is not None and final[1]["admitted"]
        log("FINISH", CHECK, final[1] if final else None, passed)
        if not passed:
            perform(keep_root+STOP, 0., kept)
            return keep_root, "FINAL_CAUSAL_REQUEST_REFUSED"
        perform(CHECK+PULSE, online.rules.SPEED, final)
        perform(CHECK+PULSE+STOP, 0., final)
        return CHECK+PULSE, "CERTIFIED_A_NAVIGATION"


def rehearsal():
    check = ref.read(SCREEN / "drive/RESULT.json")["cases"]
    expected = next(row for row in check if row["arm"] == OUT.name)["rows"][0]
    assert expected["native_tick"] == CHECK and expected["status"] == "computed"
    wanted = next(value for value in expected["actions"] if value["pulse_native"] == PULSE)
    fixture = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    source = own_reference(OUT.name) / "vehicle"
    setup = ref.read(source / "SETUP.json")
    task = ref.read(OUT / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    commands = ref.read(source / "BODY_COMMANDS.json")
    with gzip.open(source / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks

    class AtCandidateRoot(Exception):
        pass

    class Vehicle(fixture.SavedVehicle):
        def step(self, speed, yaw_rate, reverse):
            i = self.count
            if i == CHECK:
                raise AtCandidateRoot
            super().step(speed, yaw_rate, reverse)
            assert np.array_equal(self.adapter.last, self.trace["ctrl"][i, self.actuator_ids])

    structure = OUT / "REHEARSAL"
    structure.mkdir()
    with locks(), np.load(source / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        source / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial:
        rows = {name: trace[name] for name in ("qpos", "qvel", "ctrl")}
        vehicle = Vehicle(rows, initial["state"], scans, commands, setup)
        vehicle.adapter = exact.exact_adapter(ref, setup)
        try:
            execute(vehicle, dense.Gate(setup), structure, task)
        except AtCandidateRoot:
            pass
        else:
            raise RuntimeError("The second A rehearsal ended before the fixed request")
    last = json.loads((structure / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()[-1])
    assert last["action"] == "FINISH" and last["native"] == CHECK and last["tracking_fault"] is None
    proof = last["certificate"]
    assert all(proof[name] == value for name, value in wanted.items() if not name.startswith("offline_"))
    dense.online.branch.write(OUT / "REHEARSAL_RESULT.json", {
        "passed": True, "exact_prior_commands": vehicle.count,
        "live_code_certificate": proof, "new_physical_steps": 0,
    })


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    arm, operation = sys.argv[1:]
    scoped(arm)
    for name, digest in ref.read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert dense.online.branch.sha(ROOT / name) == digest, name
    if operation == "preflight":
        rehearsal()
        return
    assert operation == "capture"
    admitted = ref.read(OUT / "ADMISSION_READBACK.json")
    assert dense.online.branch.sha(OUT / "REHEARSAL_RESULT.json") == admitted["rehearsal_sha256"]
    base.HERE, base.OUT = HERE, OUT
    base.SCOPE = OUT / CASE / "NAVIGATE/drive"
    base.TASKS = OUT / "CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS = REFERENCE
    base.Gate, base.execute = dense.Gate, execute
    base.main()


if __name__ == "__main__":
    main()
