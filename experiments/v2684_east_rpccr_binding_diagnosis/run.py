"""Replay the two saved input views and capture the real solve errors."""
import hashlib
import math
import os
import sys
import traceback

import numpy as np

from dispatch import EXP, OUT, PRIOR, ROOT, load


def main():
    assert sys.argv[1:] == ["east", "saved"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for path, sha in manifest.items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        primary = sys.modules["dispatch"]
        try:
            sys.modules["dispatch"] = load(EXP / PRIOR.name / "dispatch.py", "phase_v2684_original_entry_inputs")
            entry = load(EXP / PRIOR.name / "run.py", "phase_v2684_original_entry")
        finally:
            sys.modules["dispatch"] = primary
        capture = entry.scoped(EXP / entry.ORIGINAL.name, "run.py", "phase_v2684_original_capture")
        runner = capture.bind(entry.KEY, "run.py", "phase_v2684_reference_policy")
        modules = runner.committed.reference.modules()
        driver, dense, fixed, _ = modules
        sys.path.insert(0, str(driver.OLD))
        native = entry.scoped(EXP / "v2469_dynamic_native_proposal_binding", "run.py", "phase_v2684_native_view")
        qualifier = entry.scoped(EXP / "v2644_staggered_signed_native_entry", "run.py", "phase_v2684_frozen_qualifier")
        folder = entry.ORIGINAL / entry.KEY / "drive/vehicle"
        setup = base.read(folder / "SETUP.json")
        task = base.read(entry.QUALIFICATION / entry.KEY / "TASK.json")
        measured = base.read(PRIOR / "drive/RESULT.json")["roots"]
        vehicle, _, _, _, commands, _ = runner.worker.prefix.recorded_vehicle(folder, setup, dense)
        path = np.asarray(task["signed_path"])
        cuts = [0, *(np.flatnonzero(np.diff(path[1:, 3])) + 1), len(path) - 1]
        import policy

        public = runner.worker.public_setup(setup)
        field = policy.Gate(public).footprint
        output = OUT / "drive"
        output.mkdir()
        results = {}
        for index in (3, 5):
            label = f"leg{index}"
            earlier = measured[label]
            tick, gear = earlier["native_tick"], earlier["expected_gear"]
            while vehicle.count < tick:
                row = commands[vehicle.count]
                vehicle.step(row[1], row[2], row[5])
            assert vehicle.maximum_ctrl_error <= 1e-8
            start, end = cuts[index - 1:index + 1]
            active = path[start:end + 1, :3].tolist()
            x, y, yaw = active[-1]
            bound = {**task, "path": active, "leg": active, "goal_xy": [x + .3 * math.cos(yaw), y + .3 * math.sin(yaw)],
                     "goal_yaw": yaw}
            destination = output / label
            profile = destination / "profile"
            profile.mkdir(parents=True)
            (destination / "SETUP.json").write_bytes((folder / "SETUP.json").read_bytes())
            view = native.ControllerView(vehicle, vehicle.scan(), destination)
            assert list(view.body()) == earlier["common_body"] and view.count == tick
            try:
                reply = qualifier.rpccr(driver, view, bound, manifest, destination)
            except Exception as error:
                reply = {"exception_type": type(error).__name__, "primary_error": str(error),
                         "frames": [{"source": frame.filename, "line": frame.lineno, "function": frame.name}
                                    for frame in traceback.extract_tb(error.__traceback__)]}
            input_proof = base.read(profile / "RPCCR_LIVE_INPUT_BINDING.json")
            assert input_proof["native_ticks"] == [tick] and input_proof["sensor_receipt_bound"]
            row = {"native_tick": tick, "expected_gear": gear, "reply": reply, "input_binding": input_proof}
            pair = reply.get("command")
            if pair is not None and all(map(math.isfinite, pair)):
                speed, yaw = pair
                row["signed_domain"] = .005 <= gear * speed <= .10000001 and abs(yaw) <= abs(speed) / 1.32 + 1e-8
                if row["signed_domain"]:
                    origin = fixed.live_origin(vehicle, vehicle.sensor_rows[-1]["time"])
                    initial = fixed.rpccr_pose.initial(origin)
                    initial["state"][4] = origin["lateral_m_s"]
                    row["certificates"] = {}
                    for duration in (5, 320):
                        predictor = runner.committed.control.predictor(fixed, runner.worker.exact, public, initial)
                        requests = np.vstack((np.broadcast_to(pair, (duration, 2)), np.zeros((2200, 2))))
                        proof, _ = runner.certify(predictor, requests, gear, field, policy, public)
                        row["certificates"][str(duration)] = proof
            results[label] = row
        base.record.save(output / "RESULT.json", base.record.transport.encoded({"completed": True, "roots": results,
            "prior_technical_censors_preserved": 2, "solver_calls": 2, "new_physical_steps": 0,
            "new_formal_assignments": 0, "saved_states_advanced": vehicle.count}))


if __name__ == "__main__":
    main()
