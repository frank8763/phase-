"""Execute the first certified true MPPI reverse proposal from the exact root."""
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

from dispatch import EXP, HERE, OUT, PRIOR, ROOT, load

PAIR = EXP / "v2645_staggered_matched_reverse_physical"
QUALIFIER = EXP / "v2644_staggered_signed_native_entry"
MOTION, STOP, ROOT_NATIVE, LIMIT = 320, 2200, 3410, 12


def original_worker():
    current = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(PAIR / "dispatch.py")
        return load(PAIR / "run.py", "v2651_original_paired_prefix")
    finally:
        sys.modules["dispatch"] = current


def configure(runner, prefix_worker):
    runner.SCREEN = OUT / "approach"
    prefix = runner.execute
    expected = runner.read(PRIOR / "drive/RESULT.json")["roots"]["reverse_entry"]["MPPI"]["identical_native_costmap_sha256"]

    def execute(vehicle, setup, modules, log, audit=None):
        import policy

        result = prefix(vehicle, setup, modules, log, audit)
        assert result["termination"] == "schedule_complete" and vehicle.count == ROOT_NATIVE
        prefix_worker.check_prefix(vehicle, log)
        driver, _, fixed, _ = modules
        task = runner.read(runner.NATIVE / "staggered_partition/TASK.json")
        signed = np.asarray(task["signed_path"])
        start = int(np.flatnonzero(signed[:, 3] == -1)[0]) - 1
        task["path"] = signed[start:, :3].tolist()
        public = runner.worker.public_setup(setup)
        field = policy.Gate(public).footprint
        root = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
        initial = fixed.rpccr_pose.initial(root)
        initial["state"][4] = root["lateral_m_s"]
        raw_log = log.parent / "NATIVE_MPPI_TRIALS.json"
        if audit is None:
            mppi = prefix_worker.import_scoped(QUALIFIER, "run.py", "v2651_fixed_mppi")
            native = prefix_worker.import_scoped(EXP / "v2469_dynamic_native_proposal_binding", "run.py", "v2651_native_view")
            view = native.ControllerView(vehicle, vehicle.sensor_rows[-1], log.parent / "vehicle")
            manifest = runner.read(OUT / "SOURCE_READBACK.json")["files"]

            def queries():
                for _ in range(LIMIT):
                    began = time.monotonic()
                    try:
                        reply = mppi.mppi(driver, view, task, manifest, log.parent)
                    except RuntimeError as error:
                        reply = {"status": None, "error": str(error), "command": None}
                    yield {"elapsed_s": time.monotonic() - began, "native": reply}
        else:
            original = runner.read(raw_log)

            def queries():
                yield from [{name: row[name] for name in ("native", "elapsed_s")} for row in original]

        selections = []
        chosen = None
        for attempt, trial in enumerate(queries()):
            assert attempt < LIMIT
            reply = trial["native"]
            if "costmap_sha256" in reply:
                assert reply["costmap_sha256"] == expected and reply["tick"] == ROOT_NATIVE
            command = reply.get("command")
            proof = None
            if (reply["status"] == 0 and command and all(map(math.isfinite, command))
                and -.1 <= command[0] <= -.005 and abs(command[1]) <= abs(command[0]) / 1.32 + 1e-12):
                requests = np.vstack((np.broadcast_to(command, (MOTION, 2)), np.zeros((STOP, 2))))
                predictor = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
                proof, locations = runner.certify(predictor, requests, -1, field, policy, public)
                direction = np.asarray([math.cos(locations[0, 2]), math.sin(locations[0, 2])])
                progress = float((locations[0, :2] - locations[-1, :2]) @ direction)
                trial["predicted_reverse_m"] = progress
                if proof["admitted"] and progress >= .01:
                    chosen = (attempt, command, proof, locations, requests)
            trial["proof"] = proof
            selections.append(trial)
            if chosen is not None:
                break

        if audit is None:
            driver.pilot.write(raw_log, selections)
        else:
            assert original == selections
        with log.open("a", buffering=1) as stream:
            def emit(row):
                stream.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")
            emit({"kind": "native_budget", "root_native": ROOT_NATIVE, "trials": len(selections),
                  "selected_index": None if chosen is None else chosen[0]})
            if chosen is None:
                assert len(selections) == LIMIT
                if any(trial["proof"] is not None and not trial["proof"]["admitted"] for trial in selections):
                    return {**result, "termination": "all_reverse_motions_refused", "classification": "safety_refusal"}
                if not any(trial["native"]["status"] == 0 for trial in selections):
                    return {**result, "termination": "native_solver_no_valid_replies", "classification": "technical_censor"}
                return {**result, "termination": "native_budget_no_qualified_reverse", "classification": "other_nonarrival"}
            _, command, proof, locations, requests = chosen
            emit({"kind": "reverse_entry", "native": ROOT_NATIVE, "command": command, "proof": proof})
            if audit is not None:
                audit(ROOT_NATIVE, ROOT_NATIVE + len(requests), (ROOT_NATIVE, locations, proof))
            runner.committed.advance(vehicle, requests)
            result["executed_gears"].append({"gear": -1, "motion_native": MOTION, "stop_native": STOP})
            result["motion_native"] += MOTION
            result["physical_steps"] = vehicle.count
            emit({"kind": "terminal", **result})
            return result

    runner.execute = execute
    runner.HERE, runner.OUT, runner.METHOD = HERE, OUT, "MPPI-FIRST-ADMITTED-OF-12"


def main():
    assert sys.argv[1:] == ["mppi", "capture"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        before = original_worker()
        runner = before.import_scoped(before.PARENT, "run.py", "v2651_reference")
        configure(runner, before)
        modules = runner.committed.reference.modules()
        sys.path.insert(0, str(modules[0].OLD))
        drive = OUT / "mppi/drive"
        drive.mkdir(parents=True)
        runner.capture(drive, modules)


if __name__ == "__main__":
    main()
