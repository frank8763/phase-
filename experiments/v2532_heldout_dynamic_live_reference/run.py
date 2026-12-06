"""Drive the public route reference with online causal full-stop certificates."""
import gzip
import hashlib
import json
import math
import os
import subprocess
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, HERE, OUT, PRIOR, ROOT, STATIC, STATIONARY, load

# Load the unique certificate interface before legacy imports modify sys.path.
certificate = load(EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py")
DEPARTURE, PREFIX, STOP, NORMAL = 2800, certificate.PREFIX, certificate.STOP, 12000
HOLD_TICKS = (0, 1000, 2000, DEPARTURE)


def packet_at(vehicle):
    packets = vehicle.sensor_rows
    if packets and packets[-1]["native_tick"] == vehicle.count:
        return packets[-1]
    return vehicle.scan()


def advance(vehicle, until, command):
    while vehicle.count < until:
        if vehicle.count%PREFIX == 0:
            packet_at(vehicle)
        vehicle.step(*command, False)


def outcome(vehicle, task):
    x,y,yaw,*_ = vehicle.body()
    distance = math.dist((x,y), task["goal_xy"])
    heading = abs(math.remainder(yaw-task["goal_yaw"], math.tau))
    return distance,heading


def modules():
    driver = load(EXP/"v2330_static_terminal_alignment/paired_drive.py")
    dense = load(EXP/"v2390_dense_causal_prospective/run.py")
    fixed = load(EXP/"v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT = STATIC
    guard = load(EXP/"v2305_crossing_brake/screen.py")
    from policy import motion_tracker
    return driver, dense, fixed, SimpleNamespace(GEOMETRY=guard,motion_tracker=motion_tracker)


def execute(vehicle, setup, task, driver, dense, fixed, geometry, path, audit=None, paired=None):
    # Only published geometry and current measurements enter the predictor.
    public = {key: setup[key] for key in ("known","limits","slew_per_second","actuator_ids","dt")}
    actor = dense.ref.GATES["RP-CCR-AXIS"](public)
    model = fixed.ProductionGate(public)
    from adaptive import TIMES

    shape = (len(TIMES),1,2)
    strip = {"lo":np.broadcast_to([-2.8,-5.],shape),"hi":np.broadcast_to([-2.1,5.],shape)}
    fallback = None
    status, fault = "MOVING_HORIZON", None
    with path.open("x",buffering=1) as log:
        def emit(value):
            log.write(json.dumps(value,allow_nan=False)+"\n")

        for index,tick in enumerate(HOLD_TICKS):
            assert vehicle.count == tick
            proof, states = actor.try_pulse(dense.base.current_origin(vehicle),0,strip)
            assert proof["required_raw_m"] == certificate.FLOOR and len(states)==certificate.FORECAST+1
            emit({"tick":tick,"kind":"STATIONARY_HOLD","certificate":proof})
            if not proof["admitted"]:
                status = "STATIONARY_HOLD_REFUSED"
                break
            fallback = (tick, states[:,:3], strip, proof["minimum_raw_m"], "public_hold")
            if tick < DEPARTURE:
                following = HOLD_TICKS[index+1]
                if audit is not None:
                    audit(tick,following,fallback)
                advance(vehicle,following,(0.,0.))
        assert fallback is not None
        if status != "STATIONARY_HOLD_REFUSED":
            if paired is not None:
                paired(vehicle)
            follower = driver.Reference(task)
            last_scan = -1
            while True:
                tick = vehicle.count
                scan = packet_at(vehicle)
                distance, heading = outcome(vehicle, task)
                if distance <= task["pose_stop_radius_m"] and heading <= .15:
                    status = "POSE_STOP_TRIGGER"
                    break
                if tick >= DEPARTURE+NORMAL:
                    break
                try:
                    for packet in vehicle.sensor_rows[last_scan+1:]:
                        actor.observe({field:packet[field] for field in ("native_tick","time","ranges","xy","yaw")})
                    last_scan = len(vehicle.sensor_rows)-1
                    forecast = actor.bundle()
                    if forecast is None:
                        status = "NO_CAUSAL_TRACK"
                        break
                    proxy = SimpleNamespace(body=vehicle.body,scan=lambda:scan)
                    v,w,_ = follower.solve(proxy,task["goal_xy"])
                    command = (v,w)
                    live = fixed.live_origin(vehicle,scan["time"])
                    proof, _, _, poses, _ = certificate.evaluate(model,live,command,actor,geometry,forecast)
                except (ValueError, AssertionError, RuntimeError) as error:
                    fault = f"{type(error).__name__}: {error}"
                    status = "CAUSAL_OR_PREDICTOR_ERROR"
                    break
                emit({"tick":tick,"kind":"ROUTE","certificate":proof})
                if not proof["admitted"]:
                    status = "ROUTE_CERTIFICATE_REFUSED"
                    break
                reserve = min(proof[k] for k in ("static_motion_m","static_stop_m","actor_motion_m","actor_stop_m"))
                fallback = (tick,poses,forecast,reserve,"route")
                if audit is not None:
                    audit(tick,tick+PREFIX,fallback)
                advance(vehicle,tick+PREFIX,command)

        start, _, _, _, kind = fallback
        normal = start + (PREFIX if kind=="route" else 0)
        stop_end = normal+STOP
        assert normal <= vehicle.count < stop_end
        if audit is not None:
            audit(vehicle.count,stop_end,fallback)
        emit({"tick":vehicle.count,"kind":"TERMINAL","status":status,"fault":fault,
              "retained_root":start,"normal_native":normal,"stop_end":stop_end})
        advance(vehicle,stop_end,(0.,0.))
        packet_at(vehicle)
    return normal,status,fault


def prefix_pair(folder, vehicle):
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as archived:
        assert all(np.array_equal(np.asarray([row[name] for row in vehicle.rows]), archived[name][:DEPARTURE])
                   for name in ("qpos","qvel","ctrl","mocap_pos","mocap_quat","time"))
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets = json.load(stream)
    assert vehicle.sensor_rows == packets[:len(vehicle.sensor_rows)]


def run(base, driver, dense, fixed, geometry, key, output):
    folder = PRIOR/key
    task, known = (base.read(folder/name) for name in ("TASK.json","PUBLIC_MAP.json"))
    proof = folder/"REFERENCE/drive/vehicle"
    mover = load(EXP/"v2522_heldout_dynamic_zero_admission/run.py")
    vehicle = None
    try:
        vehicle,_ = mover.make_vehicle(driver,output,task,known)
        setup = base.read(vehicle.out/"SETUP.json")
        with np.load(proof/"INITIAL_STATE.npz",allow_pickle=False) as initial:
            assert np.array_equal(vehicle.initial,initial["state"])
        assert setup == base.read(proof/"SETUP.json")
        with gzip.open(proof/"SENSORS.json.gz","rt") as stream:
            initial_packet, = json.load(stream)
        assert vehicle.scan() == initial_packet
        name = "LIVE-DYNAMIC-REFERENCE"
        normal,status,fault = execute(vehicle,setup,task,driver,dense,fixed,geometry,
            output/"MOVING_CERTIFICATES.jsonl",
            paired=lambda actual:prefix_pair(STATIONARY/key/"drive/vehicle",actual))
        stats = vehicle.finish()
        assert stats["root_guard_native_count"] == stats["fully_recorded_native"] == normal+STOP
        from qualify_capability import replay_capability
        replay = replay_capability(vehicle)
        assert replay["passed"] and replay["replay_native"] == normal+STOP
        distance,heading = outcome(vehicle,task)
        label = "technical_censor" if fault else (
            "strict_arrival" if distance<=.45 and heading<=.15 and stats["final_translation_speed_m_s"]<=.03
            else "other_nonarrival" if status in ("MOVING_HORIZON","POSE_STOP_TRIGGER")
            else "safety_refusal")
        driver.pilot.write(output/"REPLAY.json",replay)
        driver.pilot.write(output/"SOURCE_MANIFEST.json",{"remote_source_barrier":True,
            "readback_sha256":driver.pilot.sha(OUT/"SOURCE_READBACK.json")})
        driver.pilot.write(output/"CAPABILITY_SUMMARY.json",{"method":name,
            "normal_native":normal,"stop_native":STOP,"actual_native":stats["actual_native"],
            "recorded_native":stats["fully_recorded_native"],"bad_contacts":stats["bad_contacts"],
            "minimum_clearance_m":stats["minimum_actual_clearance_m"],"live_sensor_packets":len(vehicle.sensor_rows),
            "solver_calls":max(0,(normal-DEPARTURE)//PREFIX)})
        subprocess.run([sys.executable,"-B",str(driver.OLD/"independent_audit.py"),str(output),name],check=True)
        subprocess.run([sys.executable,"-B",str(HERE/"moving_audit.py"),str(output),key],check=True)
        driver.pilot.write(output/"RESULT.json",{"passed":True,"classification":label,"termination":status,
            "fault":fault,"normal_native":normal,"movement_native":max(0,normal-DEPARTURE),
            "physical_steps":stats["actual_native"],"stop_native":STOP,"goal_distance_m":distance,"heading_error_rad":heading,
            "minimum_clearance_m":stats["minimum_actual_clearance_m"],"bad_contacts":stats["bad_contacts"],
            "replay_maximum_error":replay["maximum_qpos_qvel_ctrl_mocap_error"],"new_formal_outcomes":0})
    except Exception as error:
        if vehicle is not None:
            vehicle.finish()
        driver.pilot.write(output/"FAILURE.json",{"error":f"{type(error).__name__}: {error}",
            "physical_steps":None if vehicle is None else vehicle.count})
        raise


def main():
    key,stage = sys.argv[1:]
    key = key.replace("-","_")
    assert stage=="capture" and os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    driver,dense,fixed,geometry = modules()
    output = OUT/key/"drive"
    output.mkdir(parents=True)
    with base.locks():
        for name,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected,name
        run(base,driver,dense,fixed,geometry,key,output)


if __name__ == "__main__":
    main()
