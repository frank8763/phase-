"""Recede by admitted five-step commands and retry only after full braking."""
import gzip
import hashlib
import json
import os
import subprocess
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import CONTRAST, EXP, HERE, OUT, PHASES, PRIOR, REFERENCE, ROOT, SCREEN, load

reference = load(EXP/"v2551_vertical_common_full_stop_departure/run.py", "vertical_original_reference")
steer = reference.steer
DEPARTURES = 3
MAX_RESCUES = 8
MAX_CONTRACTORS = 8
periodic = load(EXP/"v2361_crossing_periodic_constraint_tube/tube.py")


def intersect_axis(forecast, interval):
    if interval is None:
        return None
    low,high = forecast["lo"].copy(),forecast["hi"].copy()
    low[:,:,0] = np.maximum(low[:,:,0],interval[0][:,None])
    high[:,:,0] = np.minimum(high[:,:,0],interval[1][:,None])
    keep = (low<=high).all(axis=2)
    if not keep.any(axis=1).all():
        return None
    tick,first = np.arange(len(keep)),keep.argmax(axis=1)
    return {**forecast,"lo":np.where(keep[:,:,None],low,low[tick,first][:,None,:]),
            "hi":np.where(keep[:,:,None],high,high[tick,first][:,None,:])}


def certificate(production, root, request, actor, geometry, forecast):
    proof, _, _, poses, _ = steer.evaluate(production,root,request,actor,geometry,forecast)
    lower = min(proof[key] for key in ("static_motion_m","static_stop_m","actor_motion_m","actor_stop_m"))
    return proof, (root["native_tick"],poses,forecast,lower)


def execute(vehicle, setup, task, modules, base, key, output, verify_prefix,
            authority=None, verify_wait=None):
    driver,dense,fixed,geometry = modules
    start_source = PRIOR/key/"REFERENCE/drive"
    archived = REFERENCE/key/"drive"
    history = output/"MATCHED_PREFIX.jsonl"
    old_normal,reason,fault = reference.execute(
        vehicle,setup,task,driver,dense,fixed,geometry,history,
        base.read(start_source/"RESULT.json"),authority,verify_wait,
    )
    assert reason == "MOTION_CERTIFICATE_REFUSED" and fault is None
    assert history.read_bytes() == (archived/"REFERENCE_CERTIFICATES.jsonl").read_bytes()
    verify_prefix(vehicle)
    qualified = base.read(SCREEN/"drive/RESULT.json")["conditions"][key]
    expected = base.read(CONTRAST/"drive/RESULT.json")["conditions"][key]
    first_stop = qualified["checkpoints"][-1]["original"]
    assert vehicle.count == old_normal+steer.STOP == qualified["full_stop_native"]

    public = {key:setup[key] for key in ("known","actuator_ids","limits","slew_per_second","dt")}
    actor = reference.rotate.HorizontalGate(dense.ref.GATES["RP-CCR-AXIS"],public)
    production = fixed.ProductionGate(public)
    follower = driver.Reference(task)
    seen = moved = departures = calls = 0
    rescues = contractor_calls = 0
    history = []
    remaining = reference.CAP-(old_normal-reference.WAIT)
    status = "DEPARTURE_CAP"
    with (output/"RESTART_CERTIFICATES.jsonl").open("x",buffering=1) as stream:
        def emit(row):
            stream.write(json.dumps(row,allow_nan=False)+"\n")

        for cycle in range(DEPARTURES):
            retained = None
            while moved < remaining:
                tick = vehicle.count
                packet = reference.scan(vehicle)
                distance,heading = reference.distance(vehicle,task)
                if distance <= task["pose_stop_radius_m"] and heading <= .15:
                    status = "POSE_STOP_TRIGGER"
                    break
                try:
                    for scan in vehicle.sensor_rows[seen:]:
                        actor.observe({k:scan[k] for k in ("native_tick","time","xy","yaw","ranges")})
                        estimate = actor.axis_gate.estimate
                        if estimate is not None and scan["native_tick"] % 50 == 0:
                            cells = np.asarray(estimate["outer_state_cells"])
                            history.append((scan["time"],cells[:,0,1].min(),cells[:,1,1].max()))
                    seen = len(vehicle.sensor_rows)
                    forecast = actor.bundle()
                    if forecast is None:
                        status = "CAUSAL_TRACK_UNAVAILABLE"
                        break
                    proxy = SimpleNamespace(body=vehicle.body,scan=lambda:packet)
                    v,w,_ = follower.solve(proxy,task["goal_xy"])
                    first = tick == qualified["full_stop_native"]
                    request = qualified["fixed_original_request"] if first else (v,w)
                    root = fixed.live_origin(vehicle,packet["time"])
                    hold = None
                    if retained is None:
                        hold, _ = certificate(production,root,(0.,0.),actor,geometry,forecast)
                    proof, cert = certificate(production,root,request,actor,geometry,forecast)
                    calls += 1
                    tried = [{"variant":"reference_original","proof":proof}]
                    if first:
                        assert hold == first_stop["hold"] and proof == first_stop["restart"]
                    if not proof["admitted"] and rescues < MAX_RESCUES and (hold is None or hold["admitted"]):
                        original = proof
                        speed = .05
                        reduced = (speed,speed*(request[1]/request[0]))
                        proof,cert = certificate(production,root,reduced,actor,geometry,forecast)
                        calls += 1
                        tried.append({"variant":"reduced_original","proof":proof})
                        if not proof["admitted"] and contractor_calls < MAX_CONTRACTORS:
                            contractor_calls += 1
                            now = packet["time"]
                            times = now+np.arange(steer.FORECAST+1)*setup["dt"]
                            recent = [sample for sample in history if sample[0]>=now-40.]
                            limits = periodic.bounds(recent,times) if len(recent)>=3 else None
                            narrowed = intersect_axis(forecast,limits)
                            if narrowed is not None:
                                for variant,command in (("reference_periodic",request),("reduced_periodic",reduced)):
                                    proof,cert = certificate(production,root,command,actor,geometry,narrowed)
                                    calls += 1
                                    tried.append({"variant":variant,"proof":proof})
                                    if proof["admitted"]:
                                        break
                        if rescues == 0:
                            assert tick == expected["native"] and original == expected["proofs"]["refused"]["original"]
                            assert tried[1]["proof"] == expected["proofs"]["speed_0.050"]["original"]
                            if len(tried) >= 3:
                                assert tried[2]["proof"] == expected["proofs"]["refused"]["periodic_history"]
                            assert proof["admitted"]
                        if proof["admitted"]:
                            request = proof["request"]
                            rescues += 1
                except (AssertionError, RuntimeError, ValueError) as error:
                    fault = f"{type(error).__name__}: {error}"
                    status = "RESTART_CONTROL_FAULT"
                    break
                emit({"tick":tick,"cycle":cycle+1,"motion":proof,"stationary":hold,"tried":tried})
                if (hold is not None and not hold["admitted"]) or not proof["admitted"]:
                    status = "STOPPED_ROOT_REFUSED" if retained is None else "MOVING_CERTIFICATE_REFUSED"
                    break
                if retained is None:
                    departures += 1
                retained = cert
                if authority is not None:
                    authority(tick,tick+steer.PREFIX,cert)
                reference.advance(vehicle,tick+steer.PREFIX,request)
                moved += steer.PREFIX
            else:
                status = "MOTION_CAP"

            if retained is None:
                break
            begin = vehicle.count
            end = begin+steer.STOP
            assert retained[0]+steer.PREFIX == begin
            if authority is not None:
                authority(begin,end,retained)
            emit({"cycle":cycle+1,"stop_begin":begin,"stop_end":end,"reason":status,"fault":fault})
            reference.advance(vehicle,end,(0.,0.))
            reference.scan(vehicle)
            if status != "MOVING_CERTIFICATE_REFUSED":
                break
        else:
            status = "DEPARTURE_CAP"
        result = {"matched_full_stop_native":qualified["full_stop_native"],
                  "additional_moving_native":moved,"additional_departures":departures,
                  "admitted_recovery_commands":rescues,"periodic_contractor_calls":contractor_calls,
                  "actual_native":vehicle.count,"status":status,"fault":fault,"solver_calls":calls}
        emit(result)
    return result


def compare_history(vehicle, folder):
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as old:
        assert vehicle.count == len(old["time"])
        for name in old.files:
            assert np.array_equal(np.asarray([r[name] for r in vehicle.rows]),old[name]),name
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        assert vehicle.sensor_rows == json.load(stream)
    with gzip.open(folder/"CONTACTS.json.gz","rt") as stream:
        assert [[list(row) for row in group] for group in vehicle.contacts] == json.load(stream)


def main():
    label,stage = sys.argv[1:]
    key = label.replace("-","_")
    assert key in PHASES and stage == "capture" and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    scene = load(EXP/"v2522_heldout_dynamic_zero_admission/run.py","vertical_restart_scene")
    modules = reference.modules()
    driver = modules[0]
    task, known = (base.read(PRIOR/key/name) for name in ("TASK.json","PUBLIC_MAP.json"))
    source = REFERENCE/key/"drive/vehicle"
    scope = OUT/key/"drive"
    scope.mkdir(parents=True)
    vehicle = None
    with base.locks():
        for path,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest() == expected,path
        try:
            vehicle,_ = scene.make_vehicle(driver,scope,task,known)
            setup = base.read(vehicle.out/"SETUP.json")
            assert setup == base.read(source/"SETUP.json")
            with np.load(source/"INITIAL_STATE.npz",allow_pickle=False) as initial:
                assert np.array_equal(vehicle.initial,initial["state"])
            wait_source = PRIOR/key/"REFERENCE/drive/vehicle"
            result = execute(
                vehicle,setup,task,modules,base,key,scope,
                lambda actual:compare_history(actual,source),
                verify_wait=lambda actual:reference.verify_prefix(actual,wait_source),
            )
            stats = vehicle.finish()
            n = result["actual_native"]
            assert n == stats["fully_recorded_native"] == stats["root_guard_native_count"]
            from qualify_capability import replay_capability
            replay = replay_capability(vehicle)
            assert replay["passed"] and replay["replay_native"] == n
            method = "VERTICAL-DYNAMIC-REFUSAL-RECOVERY"
            driver.pilot.write(scope/"SOURCE_MANIFEST.json",{"remote_source_barrier":True})
            driver.pilot.write(scope/"REPLAY.json",replay)
            driver.pilot.write(scope/"CAPABILITY_SUMMARY.json",{
                "method":method,"normal_native":n-steer.STOP,"stop_native":steer.STOP,"actual_native":n,
                "recorded_native":n,"bad_contacts":stats["bad_contacts"],"minimum_clearance_m":stats["minimum_actual_clearance_m"],
                "live_sensor_packets":len(vehicle.sensor_rows),"solver_calls":result["solver_calls"],
            })
            subprocess.run([sys.executable,"-B",str(driver.OLD/"independent_audit.py"),str(scope),method],check=True)
            subprocess.run([sys.executable,"-B",str(HERE/"audit.py"),str(scope),key],check=True)
            distance,heading = reference.distance(vehicle,task)
            arrived = distance <= .45 and heading <= .15 and stats["final_translation_speed_m_s"] <= .03
            status = result["status"]
            label = ("technical_censor" if result["fault"] else "strict_arrival" if arrived else
                     "safety_refusal" if status in {"STOPPED_ROOT_REFUSED","CAUSAL_TRACK_UNAVAILABLE","DEPARTURE_CAP"}
                     else "other_nonarrival")
            driver.pilot.write(scope/"RESULT.json",{
                **result,"passed":True,"classification":label,"physical_steps":n,"stop_native":steer.STOP,
                "terminal_distance_m":distance,"heading_error_rad":heading,
                "minimum_clearance_m":stats["minimum_actual_clearance_m"],"bad_contacts":stats["bad_contacts"],
                "replay_error":replay["maximum_qpos_qvel_ctrl_mocap_error"],
            })
        except Exception as error:
            if vehicle is not None:
                vehicle.finish()
            driver.pilot.write(scope/"FAILURE.json",{"error":f"{type(error).__name__}: {error}",
                "physical_steps":None if vehicle is None else vehicle.count})
            raise


if __name__ == "__main__":
    main()
