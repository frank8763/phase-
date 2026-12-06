"""Find the first control and state discrepancy without a new vehicle run."""
import ctypes
import hashlib
import math
import os
import sys

import numpy as np

from dispatch import EXP, PRIOR, REFERENCE, ROOT, OUT, UNMATCHED, load

STOP = 2200
TOLERANCE = 1e-8


def parent():
    path = EXP / "v2637_staggered_signed_reference_physical"
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(path / "dispatch.py")
        return load(path / "run.py", "v2654_physical_reference")
    finally:
        sys.modules["dispatch"] = previous


def first(left, right):
    error = abs(left - right)
    indices = np.flatnonzero(error.max(axis=1) > TOLERANCE)
    return {"first_native_offset": int(indices[0]) + 1 if len(indices) else None,
            "maximum_absolute_error": float(error.max()),
            "left_at_first": left[indices[0]].tolist() if len(indices) else None,
            "left_before_first": left[indices[0] - 1].tolist() if len(indices) and indices[0] else None,
            "right_before_first": right[indices[0] - 1].tolist() if len(indices) and indices[0] else None,
            "right_at_first": right[indices[0]].tolist() if len(indices) else None}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for path, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha, path
        runner = parent()
        driver, dense, fixed, _ = runner.committed.reference.modules()
        sys.path.insert(0, str(driver.OLD))
        import kernel
        import policy

        archive = REFERENCE / "vehicle"
        setup = runner.read(archive / "SETUP.json")
        public = runner.worker.public_setup(setup)
        vehicle, _, _, _, commands, _ = runner.worker.prefix.recorded_vehicle(archive, setup, dense)
        results = runner.read(PRIOR / "drive/RESULT.json")
        assert results["native_return_code"] == 0 and not results["predicted_arrival_and_full_brakes"]
        for row in commands[:results["root_native"]]:
            vehicle.step(row[1], row[2], row[5])
        assert vehicle.count == 3410 and vehicle.maximum_ctrl_error == 0.
        root = fixed.live_origin(vehicle, vehicle.scan()["time"])
        origin = fixed.rpccr_pose.initial(root)
        origin["state"][4] = root["lateral_m_s"]
        native = np.asarray(origin["state"], dtype=np.float64)
        memory = np.r_[origin["last_ctrl"], origin["integral"]]
        limits, rates = np.asarray(public["limits"]), np.asarray(public["slew_per_second"])
        p = kernel.PARAMETERS
        assert fixed.rpccr_pose.PARAMETERS == p
        params = np.asarray([p["gain_a"], p["steering_rate_b"], *p["steering_discrete"], *p["speed_discrete"],
                             *p["lateral_discrete"], p["curvature_speed_coefficient"]])
        lib = ctypes.CDLL(str(UNMATCHED / "solvers/RPCCR_COMMON_ALLOCATOR_SEARCH.so"))
        arr = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
        lib.expand.argtypes = [arr, arr, arr, arr, ctypes.c_int, ctypes.c_int, arr, arr, arr, arr, arr, arr]
        lib.expand.restype = ctypes.c_int
        cpp_states, cpp_ctrl, analytic_states, analytic_ctrl, common_states, common_ctrl = [], [], [], [], [], []
        analytical = kernel.Predictor(kernel.public_setup(public), origin, p)
        common = runner.committed.control.predictor(fixed, runner.worker.exact, public, origin)
        cap = math.atan(.6 / 1.32)
        targets = np.linspace(-cap, cap, 5)
        actions = [*results["controls"]]
        if actions[-1][0] != 10:
            actions.append([10, STOP, actions[-1][2] + STOP])
        boundaries = []
        offset = 0
        for code, length, _ in actions:
            speed = .08 if code < 5 else -.03 if code < 10 else 0.
            target = float(targets[code % 5]) if code < 10 else 0.
            yaw = speed * math.tan(target) / .6
            states = np.zeros((length, 8))
            controls = np.zeros((length, 4))
            end_memory = np.zeros(5)
            assert lib.expand(native, memory, np.array([target]), np.array([speed]), 1, length,
                              limits, rates, params, states, controls, end_memory) == 0
            native, memory = states[-1].copy(), end_memory
            cpp_states.extend(states)
            cpp_ctrl.extend(controls)
            for _ in range(length):
                state, control = analytical.step(speed, yaw)
                analytic_states.append(state.copy())
                analytic_ctrl.append(control.copy())
                state, control = common.step(speed, yaw)
                common_states.append(state.copy())
                common_ctrl.append(control.copy())
            offset += length
            if code == 10:
                end = np.asarray([cpp_states[-1], analytic_states[-1], common_states[-1]])
                boundaries.append({"native_offset": offset, "end_poses": end[:, :3].tolist(),
                                  "common_cpp_position_error_m": float(np.linalg.norm(end[2, :2] - end[0, :2]))})

        models = {"cpp_search": (np.asarray(cpp_states), np.asarray(cpp_ctrl)),
                  "python_analytical": (np.asarray(analytic_states), np.asarray(analytic_ctrl)),
                  "python_common": (np.asarray(common_states), np.asarray(common_ctrl))}
        field = policy.Gate(public).footprint
        clearances = {label: float(policy.pose_values(field, trace[:, :3]).min() - runner.committed.shared.GEOMETRY_PADDING)
                      for label, (trace, _) in models.items()}
        action_bounds = np.asarray([row[2] for row in actions])
        report = {}
        for label in ("python_analytical", "python_common"):
            states, controls = models[label]
            report[label] = {"states": first(models["cpp_search"][0], states), "controls": first(models["cpp_search"][1], controls)}
            first_at = report[label]["controls"]["first_native_offset"]
            if first_at is not None:
                action_id = int(np.searchsorted(action_bounds, first_at))
                report[label]["first_control_action"] = actions[action_id]
                report[label]["first_control_prior_action"] = actions[action_id - 1] if action_id else None
        drive = OUT / "drive"
        drive.mkdir()
        output = drive / "ALLOCATOR_TRACES.npz"
        np.savez_compressed(output, **{label + suffix: data for label, pair in models.items()
                                      for suffix, data in zip(("_states", "_controls"), pair)})
        base.record.save(drive / "RESULT.json", base.record.transport.encoded({
            "completed": True, "root_native": vehicle.count, "tolerance": TOLERANCE, "compared_steps": offset,
            "clearance_minima_m": clearances, "gear_boundaries": boundaries, "divergence_vs_cpp": report,
            "evidence_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            "new_physical_steps": 0, "new_replays": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
