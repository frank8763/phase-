"""Use the same moving reference with a common certified stationary period."""
import gzip
import hashlib
import json
import os
import subprocess
import sys

import numpy as np

from dispatch import DEPARTURE, EXP, HERE, KEYS, OUT, PRIOR, REQUESTS, ROOT, ROUTES, TRACE, load


reference = load(EXP / "v2733_east_dynamic_moving_reference/run.py", "phase_v2813_frozen_reference")
rotation = load(EXP / "v2547_vertical_dynamic_native_zero/horizontal_axis.py", "phase_v2813_bound_rotation")
WAIT, STOP, execute = reference.WAIT, reference.STOP, reference.execute
base_modules = reference.modules
reference.WAIT = DEPARTURE
reference.HOLD = (*sorted({*range(0, DEPARTURE, 1000), WAIT}), DEPARTURE)


def bind(key):
    path, cap, axis = ROUTES[key]
    reference.REQUESTS, reference.CAP = path, cap

    def modules():
        driver, dense, fixed, geometry = base_modules()
        if axis == (1., 0.):
            factory = dense.ref.GATES["RP-CCR-AXIS"]
            dense.ref.GATES = {**dense.ref.GATES, "RP-CCR-AXIS": lambda setup: rotation.HorizontalGate(factory, setup)}
        return driver, dense, fixed, geometry

    reference.modules = modules


def modules():
    return reference.modules()


def verify_initial_prefix(vehicle, anchor):
    with np.load(anchor / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        for key in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat", "time"):
            assert np.array_equal(trace[key], np.asarray([row[key] for row in vehicle.rows[:WAIT]])), key
    with gzip.open(anchor / "SENSORS.json.gz", "rt") as stream:
        assert json.load(stream) == vehicle.sensor_rows[:WAIT // 5 + 1]
    with gzip.open(anchor / "CONTACTS.json.gz", "rt") as stream:
        assert json.load(stream) == json.loads(json.dumps(vehicle.contacts[:WAIT + 1]))


def main():
    label, stage = sys.argv[1:]
    key = label.replace("-", "_")
    assert key in KEYS and stage == "capture"
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    scene = load(EXP / "v2706_north_dynamic_native_zero/scene.py", "phase_v2813_registered_scene")
    slot, anchor = PRIOR / key, TRACE[key] / "vehicle"
    drive = OUT / key / "drive"
    with base.locks():
        source = base.read(OUT / "SOURCE_READBACK.json")
        for name, expected in source["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
        task = base.read(slot / "TASK.json")
        known = base.read(slot / "PUBLIC_MAP.json")
        public = {name: task[name] for name in ("goal_xy", "goal_yaw", "pose_stop_radius_m")}
        assert tuple(task["actor"]["axis_xy"]) == ROUTES[key][2]
        entry = base.read(slot / "REFERENCE/drive/RESULT.json")
        bind(key)
        driver, dense, fixed, geometry = modules()
        drive.mkdir(parents=True)
        vehicle, finished = None, False
        try:
            vehicle, _ = scene.make_vehicle(driver, drive, task, known)
            setup = base.read(vehicle.out / "SETUP.json")
            assert setup == base.read(anchor / "SETUP.json")
            with np.load(anchor / "INITIAL_STATE.npz", allow_pickle=False) as state:
                assert np.array_equal(vehicle.initial, state["state"])
            with gzip.open(anchor / "SENSORS.json.gz", "rt") as packets:
                assert reference.scan(vehicle) == json.load(packets)[0]
            normal, reason, fault = execute(vehicle, setup, public, driver, dense, fixed, geometry,
                                           drive / "REFERENCE_CERTIFICATES.jsonl", entry,
                                           matched_prefix=lambda actual: verify_initial_prefix(actual, anchor))
            verify_initial_prefix(vehicle, anchor)
            stats = vehicle.finish()
            finished = True
            count = normal + STOP
            assert stats["fully_recorded_native"] == stats["root_guard_native_count"] == count
            assert stats["bad_contacts"] == 0 and stats["minimum_actual_clearance_m"] >= .15
            from qualify_capability import replay_capability

            replay = replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"] == count and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
            method = "SUPPLEMENTAL-DYNAMIC-REFERENCE"
            driver.pilot.write(drive / "REPLAY.json", replay)
            driver.pilot.write(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "frozen_commit": source["commit"]})
            driver.pilot.write(drive / "CAPABILITY_SUMMARY.json", {
                "method": method, "normal_native": normal, "stop_native": STOP, "actual_native": count,
                "recorded_native": count, "bad_contacts": 0, "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": 0,
                "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            })
            subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), method], check=True)
            subprocess.run([sys.executable, "-B", str(HERE / "audit.py"), str(drive), key], check=True)
            distance, heading = reference.distance(vehicle, public)
            arrived = distance <= .45 and heading <= .15 and stats["final_translation_speed_m_s"] <= .03
            classification = ("technical_censor" if fault else "strict_arrival" if arrived else
                              "safety_refusal" if "REFUSED" in reason else "other_nonarrival")
            driver.pilot.write(drive / "RESULT.json", {
                "passed": True, "condition": key, "classification": classification, "termination": reason,
                "physical_steps": count, "movement_native": max(0, normal - DEPARTURE), "matched_physical_stop_history": WAIT,
                "requested_departure_native": DEPARTURE,
                "stop_native": STOP, "terminal_distance_m": distance, "heading_error_rad": heading,
                "minimum_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": 0,
                "replay_error": replay["maximum_qpos_qvel_ctrl_mocap_error"],
            })
        except Exception as error:
            driver.pilot.write(drive / "FAILURE.json", {
                "error": f"{type(error).__name__}: {error}", "physical_steps": 0 if vehicle is None else vehicle.count,
            })
            if vehicle is not None and not finished:
                vehicle.finish()
            raise


if __name__ == "__main__":
    main()
