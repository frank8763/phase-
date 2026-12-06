"""Recreate the verified reference prefix and add the qualified correction."""
import gzip
import hashlib
import json
import os
import sys

import numpy as np

from dispatch import CORRECTION, EXP, HERE, OUT, PREVIOUS, REFERENCE, ROOT, STOP, load

PARENT = EXP / "v2656_staggered_rpccr_physical_continuation"


def frozen_continuation():
    current = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(PARENT / "dispatch.py")
        return load(PARENT / "run.py", "v2658_rpccr_continuation_prefix")
    finally:
        sys.modules["dispatch"] = current


def verify_prefix(vehicle, log):
    folder = REFERENCE / "vehicle"
    assert log.read_bytes() == (REFERENCE / "SIGNED_BLOCKS.jsonl").read_bytes()
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as reference:
        for name in ("qpos", "qvel", "ctrl", "time"):
            if hasattr(vehicle, "trace"):
                observed = vehicle.trace[name][:vehicle.count]
            else:
                observed = np.asarray([row[name] for row in vehicle.rows])
            assert np.array_equal(reference[name], observed), name
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        assert vehicle.sensor_rows == json.load(stream)


def continue_reference(runner):
    prefix = runner.execute

    def execute(vehicle, setup, modules, log, audit=None):
        import policy

        prior = prefix(vehicle, setup, modules, log, audit)
        proof = runner.read(PREVIOUS / "drive/RESULT.json")
        origin = vehicle.count
        if prior["termination"] != "schedule_complete":
            return prior
        assert origin == proof["root_native"] == 18685
        verify_prefix(vehicle, log)
        assert np.linalg.norm(vehicle.d.qvel[:2]) <= .003 and abs(vehicle.d.qvel[5]) <= .003
        assert np.max(abs(vehicle.adapter.last[2:])) <= 1e-10
        _, _, fixed, _ = modules
        public = runner.worker.public_setup(setup)
        field = policy.Gate(public).footprint

        def predictor():
            root = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
            initial = fixed.rpccr_pose.initial(root)
            initial["state"][4] = root["lateral_m_s"]
            return runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)

        selected = proof["selected"]
        requests = np.asarray(runner.read(PREVIOUS / "drive/CORRECTION_REQUESTS.json"))
        assert requests.shape == (CORRECTION + STOP, 2)
        assert np.all(requests[:CORRECTION] == selected["command"]) and np.all(requests[CORRECTION:] == 0.)
        assert np.all(requests[:CORRECTION, 0] < 0.)
        hold, _ = runner.certify(predictor(), requests[CORRECTION:], 1, field, policy, public)
        correction, poses = runner.certify(predictor(), requests, -1, field, policy, public)
        assert hold == proof["hold"] and correction == selected["proof"]
        with log.open("a", buffering=1) as stream:
            def emit(row):
                stream.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")

            emit({"kind": "correction", "native": origin, "hold": hold, "proof": correction})
            if not hold["admitted"] or not correction["admitted"]:
                return {**prior, "classification": "safety_refusal", "termination": "correction_refused"}
            if audit is not None:
                audit(origin, origin + len(requests), (origin, poses, correction))
            runner.committed.advance(vehicle, requests)
            prior["executed_gears"].append({"gear": -1, "motion_native": CORRECTION, "stop_native": STOP})
            prior["motion_native"] += CORRECTION
            prior["physical_steps"] = vehicle.count
            emit({"kind": "terminal", **prior})
        return prior

    runner.execute = execute


def main():
    assert sys.argv[1:] == ["rpccr", "capture"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        continuation = frozen_continuation()
        original = continuation.prefix_worker()
        runner = original.import_scoped(original.PARENT, "run.py", "v2658_static_parent")
        continuation.configure(runner, original)
        continue_reference(runner)
        runner.HERE, runner.OUT, runner.METHOD = HERE, OUT, "ROUTE-PRIORITY-RP-CCR-TERMINAL"
        modules = runner.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        drive = OUT / "rpccr/drive"
        drive.mkdir(parents=True)
        runner.capture(drive, modules)


if __name__ == "__main__":
    main()
