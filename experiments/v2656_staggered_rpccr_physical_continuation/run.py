"""Run the native RP-CCR proposal under fresh common braking checks."""
import hashlib
import json
import os
import sys

import numpy as np

from dispatch import EXP, HERE, OUT, APPROACH, PRIOR, ROOT, load

PAIR = EXP / "v2645_staggered_matched_reverse_physical"
STOP, BLOCK = 2200, 400


def prefix_worker():
    original = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(PAIR / "dispatch.py")
        return load(PAIR / "run.py", "v2656_paired_prefix")
    finally:
        sys.modules["dispatch"] = original


def configure(runner, worker):
    runner.HERE, runner.OUT, runner.METHOD = HERE, OUT, "ROUTE-PRIORITY-RP-CCR"
    runner.SCREEN = APPROACH
    prefix = runner.execute
    selection = runner.read(PRIOR / "drive/RESULT.json")
    requests = np.asarray(runner.read(PRIOR / "drive/SIGNED_REQUESTS.json"))
    assert selection["predicted_arrival_and_full_brakes"]
    assert [(row["gear"], row["motion_native"], row["stop_native"]) for row in selection["segments"]] == [
        (-1, 1125, STOP), (1, 9750, STOP)]
    assert requests.shape == (1125 + 9750 + 2 * STOP, 2) and np.isfinite(requests).all()
    assert np.all(abs(requests[:, 1]) <= abs(requests[:, 0]) / 1.32 + 1e-12)

    def execute(vehicle, setup, modules, log, audit=None):
        import policy

        outcome = prefix(vehicle, setup, modules, log, audit)
        assert outcome["termination"] == "schedule_complete" and vehicle.count == selection["root_native"] == 3410
        worker.check_prefix(vehicle, log)
        public = runner.worker.public_setup(setup)
        field = policy.Gate(public).footprint
        fixed = modules[2]
        stop = np.zeros((STOP, 2))

        def fresh():
            root = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
            initial = fixed.rpccr_pose.initial(root)
            initial["state"][4] = root["lateral_m_s"]
            return runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)

        model = fresh()
        checked = 0
        for row in selection["segments"]:
            length = row["motion_native"] + STOP
            candidate = requests[checked:checked + length]
            assert np.array_equal(candidate[-STOP:], stop)
            modeled, _ = runner.certify(model, candidate, row["gear"], field, policy, public)
            assert modeled == row["proof"] and modeled["admitted"]
            checked += length
        assert checked == len(requests)

        def move(commands, certificate):
            count = vehicle.count
            assert certificate[0] <= count < count + len(commands) <= certificate[0] + len(certificate[1]) - 1
            if audit is not None:
                audit(count, count + len(commands), certificate)
            runner.committed.advance(vehicle, commands)

        offset = 0
        with log.open("a", buffering=1) as stream:
            def emit(row):
                stream.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")

            for phase in selection["segments"]:
                gear, duration = phase["gear"], phase["motion_native"]
                origin = vehicle.count
                if (np.linalg.norm(vehicle.d.qvel[:2]) > .003 or abs(vehicle.d.qvel[5]) > .003
                    or np.max(abs(vehicle.adapter.last[2:])) > 1e-10):
                    outcome.update(termination="rpccr_gear_interlock_refused", classification="safety_refusal")
                    break
                hold, poses = runner.certify(fresh(), stop, gear, field, policy, public)
                emit({"kind": "rpccr_hold", "native": origin, "gear": gear, "proof": hold})
                if not hold["admitted"]:
                    outcome.update(termination="rpccr_hold_refused_after_complete_stop", classification="safety_refusal")
                    break
                retained = (origin, poses, hold)
                moved = 0
                while moved < duration:
                    begin = vehicle.count
                    length = min(BLOCK, duration - moved)
                    block = requests[offset + moved:offset + moved + length]
                    assert np.all(gear * block[:, 0] > 0.)
                    proof, poses = runner.certify(fresh(), np.vstack((block, stop)), gear, field, policy, public)
                    emit({"kind": "rpccr_block", "native": begin, "gear": gear, "duration": length, "proof": proof})
                    if not proof["admitted"]:
                        outcome.update(termination="rpccr_motion_block_refused", classification="safety_refusal")
                        break
                    retained = (begin, poses, proof)
                    move(block, retained)
                    moved += length
                stop_start = vehicle.count
                assert retained[0] + len(retained[1]) - 1 == stop_start + STOP
                move(stop, retained)
                emit({"kind": "rpccr_stop", "native": stop_start, "gear": gear, "duration": STOP})
                outcome["executed_gears"].append({"gear": gear, "motion_native": moved, "stop_native": STOP})
                outcome["motion_native"] += moved
                if moved < duration:
                    break
                offset += duration + STOP
            outcome["physical_steps"] = vehicle.count
            emit({"kind": "terminal", **outcome})
        return outcome

    runner.execute = execute


def main():
    assert sys.argv[1:] == ["rpccr", "capture"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, digest in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        before = prefix_worker()
        runner = before.import_scoped(before.PARENT, "run.py", "v2656_physical_reference")
        configure(runner, before)
        modules = runner.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        drive = OUT / "rpccr/drive"
        drive.mkdir(parents=True)
        runner.capture(drive, modules)


if __name__ == "__main__":
    main()
