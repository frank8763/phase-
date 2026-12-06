"""Physically observe at rest under the verified public-strip stop contract."""
import gzip
import json
import os
import subprocess
import sys

import numpy as np

from dispatch import EXP, HERE, OUT, PRIOR, ROOT, load

STOP, FORECAST, CHECK, NORMAL = 2200, 2300, 1000, 2800
FLOOR = 0.24353421020226934
CHECKPOINTS = (*range(0, NORMAL, CHECK), NORMAL)


def hold_gate(dense, setup):
    from adaptive import TIMES

    public = {key: setup[key] for key in ("known", "limits", "slew_per_second", "actuator_ids")}
    assert len(TIMES) == FORECAST+1 and FORECAST >= STOP
    shape = (len(TIMES), 1, 2)
    strip = {"lo": np.broadcast_to([-2.8, -5.], shape), "hi": np.broadcast_to([-2.1, 5.], shape)}
    return dense.ref.GATES["RP-CCR-AXIS"](public), strip


def advance(vehicle, until):
    while vehicle.count < until:
        if not vehicle.count % 5 and (not vehicle.sensor_rows or vehicle.sensor_rows[-1]["native_tick"] < vehicle.count):
            vehicle.scan()
        vehicle.step(0., 0., False)


def run(key, base, driver, dense, sensor_audit, folder, output):
    parent = load(EXP/"v2522_heldout_dynamic_zero_admission/run.py")
    task, public_map = (base.read(folder/name) for name in ("TASK.json", "PUBLIC_MAP.json"))
    ready = folder/"REFERENCE/drive"
    with gzip.open(ready/"vehicle/SENSORS.json.gz", "rt") as stream:
        initial_packet, = json.load(stream)
    vehicle = None
    try:
        vehicle, _ = parent.make_vehicle(driver, output, task, public_map)
        setup = base.read(vehicle.out/"SETUP.json")
        with np.load(ready/"vehicle/INITIAL_STATE.npz", allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial, initial["state"])
        assert setup == base.read(ready/"vehicle/SETUP.json")
        assert setup["model_sha256"] == driver.pilot.sha(ready/"vehicle/scene_model.mjb")
        assert vehicle.scan() == initial_packet
        trace_zero = {"qpos": np.empty((0, vehicle.m.nq)), "time": np.empty(0),
                      "mocap_pos": np.empty((0, vehicle.m.nmocap, 3))}
        sensor_audit(setup, trace_zero, vehicle.initial, [initial_packet], 0)
        gate, strip = hold_gate(dense, setup)
        last = None
        with (output/"STATIONARY_CERTIFICATES.jsonl").open("x", buffering=1) as journal:
            for i, tick in enumerate(CHECKPOINTS):
                assert vehicle.count == tick
                proof, candidate = gate.try_pulse(dense.base.current_origin(vehicle), 0, strip)
                assert proof["required_raw_m"] == FLOOR and len(candidate) == FORECAST+1, (proof, candidate.shape)
                if tick == 0:
                    assert proof == base.read(ready/"RESULT.json")["complete_stop_from_public_strip"]
                journal.write(json.dumps({"tick": tick, "certificate": proof}, allow_nan=False)+"\n")
                if not proof["admitted"]:
                    break
                last = tick
                if tick < NORMAL:
                    advance(vehicle, CHECKPOINTS[i+1])
        assert last is not None
        advance(vehicle, last+STOP)
        vehicle.scan()
        stats = vehicle.finish()
        assert stats["root_guard_native_count"] == stats["actual_native"] == last+STOP

        from qualify_capability import replay_capability

        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == last+STOP
        driver.pilot.write(output/"REPLAY.json", replay)
        driver.pilot.write(output/"CAPABILITY_SUMMARY.json", {
            "method": "STATIONARY-DYNAMIC-OBSERVER", "normal_native": last, "stop_native": STOP,
            "actual_native": stats["actual_native"], "recorded_native": stats["fully_recorded_native"],
            "bad_contacts": stats["bad_contacts"], "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            "live_sensor_packets": len(vehicle.sensor_rows), "solver_calls": 0,
        })
        driver.pilot.write(output/"SOURCE_MANIFEST.json", {
            "remote_source_barrier": True, "condition": key,
            "source_readback_sha256": driver.pilot.sha(OUT/"SOURCE_READBACK.json"),
        })
        subprocess.run([sys.executable, "-B", str(driver.OLD/"independent_audit.py"), str(output),
                        "STATIONARY-DYNAMIC-OBSERVER"], check=True)
        subprocess.run([sys.executable, "-B", str(HERE/"stationary_audit.py"), str(output)], check=True)
        audit = base.read(output/"TRAJECTORY_AUDIT.json")
        assert audit["passed"]
        driver.pilot.write(output/"RESULT.json", {
            "passed": True, "condition": key, "physical_steps": stats["actual_native"], "stop_steps": STOP,
            "classification": "stationary_observation_complete" if last == NORMAL else "safety_refusal",
            "normal_steps": last, "minimum_clearance_m": stats["minimum_actual_clearance_m"],
            "replay_maximum_error": replay["maximum_qpos_qvel_ctrl_mocap_error"], "bad_contacts": stats["bad_contacts"],
            "first_actor_return_native": audit["first_actor_return_native"],
            "first_three_actor_frames_native": audit["first_three_actor_frames_native"],
            "first_three_actor_attributed_causal_frames_native": audit["first_three_actor_attributed_causal_frames_native"],
            "first_three_causal_unknown_frames_native": audit["first_three_causal_unknown_frames_native"],
            "new_formal_outcomes": 0, "verified_forecast_native": FORECAST,
        })
    except Exception as exc:
        if vehicle is not None:
            vehicle.finish()
        driver.pilot.write(output/"FAILURE.json", {
            "error": f"{type(exc).__name__}: {exc}", "physical_steps": None if vehicle is None else vehicle.count,
        })
        raise


def main():
    key, stage = sys.argv[1:]
    key = key.replace("-", "_")
    assert stage == "capture" and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    sensor_audit = load(HERE/"stationary_audit.py").sensor_audit
    driver = load(EXP/"v2330_static_terminal_alignment/paired_drive.py")
    dense = load(EXP/"v2390_dense_causal_prospective/run.py")
    output = OUT/key/"drive"
    output.mkdir(parents=True)
    with base.locks():
        for name, expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert driver.pilot.sha(ROOT/name) == expected, name
        run(key, base, driver, dense, sensor_audit, PRIOR/key, output)


if __name__ == "__main__":
    main()
