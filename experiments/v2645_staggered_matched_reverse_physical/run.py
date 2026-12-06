"""Execute the same physical reverse root with two native qualified methods."""
import gzip
import hashlib
import json
import os
import sys

import numpy as np

from dispatch import ARMS, EXP, HERE, OUT, QUALIFIED, REFERENCE, ROOT, load

PARENT = EXP / "v2637_staggered_signed_reference_physical"
QUALIFIER = EXP / "v2644_staggered_signed_native_entry"
STOP = 2200
APPROACH = 3410
DURATION = 320


def import_scoped(folder, file, alias):
    original = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py")
        return load(folder / file, alias)
    finally:
        sys.modules["dispatch"] = original


def check_prefix(vehicle, log):
    folder = REFERENCE / "vehicle"
    for line, reference in zip(log.read_bytes().splitlines(),
                               (REFERENCE / "SIGNED_BLOCKS.jsonl").read_bytes().splitlines()):
        if json.loads(line)["kind"] == "terminal":
            break
        assert line == reference
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        for name in ("qpos", "qvel", "ctrl", "time", "mocap_pos", "mocap_quat"):
            observed = vehicle.trace[name][:APPROACH] if hasattr(vehicle, "trace") else np.asarray(
                [row[name] for row in vehicle.rows])
            assert np.array_equal(observed, trace[name][:APPROACH]), name
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        assert vehicle.sensor_rows == json.load(stream)[:APPROACH // 5 + 1]
    assert vehicle.count == APPROACH


def configure(runner, label):
    method = ARMS[label]
    runner.SCREEN = OUT / "approach"
    frozen = runner.execute
    record = runner.read(QUALIFIED / "drive/RESULT.json")
    expected, = record["roots"]["reverse_entry"]["returns"][method]
    assert expected["expected_gear_match"] and expected["motion_and_stop"][str(DURATION)]["admitted"]

    def execute(vehicle, setup, modules, log, audit=None):
        import policy

        result = frozen(vehicle, setup, modules, log, audit)
        assert result["termination"] == "schedule_complete" and result["motion_native"] == APPROACH - STOP
        check_prefix(vehicle, log)
        driver, _, fixed, _ = modules
        task = runner.read(runner.NATIVE / "staggered_partition/TASK.json")
        signed = np.asarray(task["signed_path"])
        begin = int(np.flatnonzero(signed[:, 3] == -1)[0]) - 1
        end = begin + int(np.flatnonzero(signed[begin + 1:, 3] == 1)[0])
        task.update(path=signed[begin:, :3].tolist(), leg=signed[begin:end + 1, :3].tolist())
        evidence = log.parent / "NATIVE_REVERSE_REPLY.json"
        if audit is None:
            qualification = import_scoped(QUALIFIER, "run.py", "v2645_frozen_native_entry")
            native = import_scoped(EXP / "v2469_dynamic_native_proposal_binding", "run.py", "v2645_controller_view")
            view = native.ControllerView(vehicle, vehicle.sensor_rows[-1], log.parent / "vehicle")
            manifest = runner.read(OUT / "SOURCE_READBACK.json")["files"]
            if method == "RPP":
                reply = qualification.rpp(driver, view, task, manifest, log.parent)
            else:
                reply = qualification.dwa(driver, view, task, manifest, True)
            driver.pilot.write(evidence, reply)
        else:
            reply = runner.read(evidence)
        pair = reply.get("command")
        public = runner.worker.public_setup(setup)
        field = policy.Gate(public).footprint
        origin = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
        initial = fixed.rpccr_pose.initial(origin)
        initial["state"][4] = origin["lateral_m_s"]
        proof = None
        if reply.get("status") == 0 and pair == expected["command"]:
            predictor = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
            requests = np.vstack((np.broadcast_to(pair, (DURATION, 2)), np.zeros((STOP, 2))))
            proof, poses = runner.certify(predictor, requests, -1, field, policy, public)
            assert proof == expected["motion_and_stop"][str(DURATION)]
        with log.open("a", buffering=1) as stream:
            def emit(row):
                stream.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")
            emit({"kind": "reverse_entry", "native": APPROACH, "method": method, "command": pair, "proof": proof})
            if proof is None:
                return {**result, "termination": "native_reverse_reply_changed", "classification": "technical_censor"}
            if not proof["admitted"]:
                return {**result, "termination": "reverse_prediction_refused", "classification": "safety_refusal"}
            if audit is not None:
                audit(APPROACH, APPROACH + len(requests), (APPROACH, poses, proof))
            runner.committed.advance(vehicle, requests)
            result["executed_gears"].append({"gear": -1, "motion_native": DURATION, "stop_native": STOP})
            result["motion_native"] += DURATION
            result["physical_steps"] = vehicle.count
            emit({"kind": "terminal", **result})
        return result

    runner.execute = execute
    runner.HERE, runner.OUT = HERE, OUT
    runner.METHOD = method


def main():
    label, mode = sys.argv[1:]
    assert label in ARMS and mode == "capture" and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for path, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        runner = import_scoped(PARENT, "run.py", "v2645_reference")
        configure(runner, label)
        modules = runner.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        output = OUT / label / "drive"
        output.mkdir(parents=True)
        runner.capture(output, modules)


if __name__ == "__main__":
    main()
