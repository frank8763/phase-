"""Compare the dynamic steering certificates against independent replay math."""
import gzip
import hashlib
import json
import os
from types import SimpleNamespace

import numpy as np

from dispatch import CONDS, EXP, OUT, PRIOR, ROOT, STATIC, STATIC_REFERENCE, load
from steering_certificate import FORECAST, PREFIX, STOP, evaluate

DEPARTURE = 2800


def check(phase, dense, saved, exact, fixed, crossing, terrain, base, specs):
    path = PRIOR/phase/"drive/vehicle"
    setup, commands = (base.read(path/name) for name in ("SETUP.json", "BODY_COMMANDS.json"))
    with gzip.open(path/"SENSORS.json.gz", "rt") as stream:
        packets = json.load(stream)[:DEPARTURE//5+1]
    with np.load(path/"NATIVE_TRACE.npz", allow_pickle=False) as archive, np.load(
        path/"INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        trace = {key: archive[key] for key in ("qpos", "qvel", "ctrl")}
        state = initial["state"]
    public = {key: setup[key] for key in ("known", "actuator_ids", "limits", "slew_per_second", "dt")}
    model = fixed.ProductionGate(public)
    vehicle = saved.SavedVehicle(trace, state, packets, commands, public)
    vehicle.adapter = exact.exact_adapter(dense.ref, public)
    assert [p["native_tick"] for p in packets] == list(range(0, DEPARTURE+1, 5))
    while vehicle.count < DEPARTURE:
        vehicle.step(0., 0., False)
    tick_time = packets[-1]["time"]
    live = fixed.live_origin(vehicle, tick_time)
    groups = {}
    for method in ("RP-CCR-AXIS", "AXIS-ABLATION"):
        tracker = dense.ref.GATES[method](public)
        for packet in packets:
            tracker.observe({key: packet[key] for key in ("native_tick", "time", "ranges", "xy", "yaw")})
        forecast = tracker.bundle()
        assert forecast is not None
        trials = []
        for row in specs:
            command = row["command"]
            v, w = command
            result, captured, root, poses, lower = evaluate(
                model, live, command, tracker, crossing, forecast)
            assert model.prove(live, v, w)["accepted"] == (
                result["legal"] and min(result["static_motion_m"],result["static_stop_m"])>=result["required_m"])
            python = fixed.prediction.Predictor(model.setup, root, fixed.rpccr_pose.PARAMETERS)
            python.adapter = exact.exact_adapter(SimpleNamespace(PRODUCTION=fixed.production), public)
            python.adapter.last = np.asarray(root["last_ctrl"]).copy()
            python.adapter.integral = root["integral"]
            reference = np.array([np.concatenate(python.step(v if i<PREFIX else 0., w if i<PREFIX else 0.))
                                  for i in range(PREFIX+STOP)])
            error = float(np.max(abs(captured-reference)))
            assert error <= 1e-8
            true_center = exact.actor_at(setup["actor"], tick_time+np.arange(FORECAST+1)*.01)
            lo, hi = (forecast[key] for key in ("lo", "hi"))
            miss = np.maximum(lo-true_center[:,None], true_center[:,None]-hi).max(axis=2).min(axis=1)
            assert max(miss) <= 1e-7
            qpos = np.zeros((len(poses),7))
            qpos[:,:2], qpos[:,3], qpos[:,6] = poses[:,:2], np.cos(poses[:,2]/2.), np.sin(poses[:,2]/2.)
            actual_clearance = terrain.clearance(qpos,true_center[:len(poses)],setup["actor"])
            assert np.all(actual_clearance+1e-7 >= lower)
            trials.append({**result, "archived_command_native": row["native_tick"], "independent_trace_error": error,
                           "actor_coverage_gap_m": max(0.,float(max(miss))),
                           "actual_actor_clearance_on_predicted_poses_m": float(actual_clearance.min())})
        groups[method] = trials
    return groups


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    dense = load(EXP/"v2390_dense_causal_prospective/run.py")
    saved = load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    fixed = load(EXP/"v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT = STATIC
    crossing = load(EXP/"v2305_crossing_brake/screen.py")
    from policy import motion_tracker
    crossing.GEOMETRY = crossing
    crossing.motion_tracker = motion_tracker
    terrain = load(EXP/"v2370_b_phase_reference_geometry/screen.py")
    with base.locks():
        for name, expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected, name
        rows = [json.loads(line) for line in (STATIC_REFERENCE/"DECISIONS.jsonl").read_text().splitlines()]
        specs = [rows[0], next(row for row in rows if row["command"][1]>=.025),
                 next(row for row in rows if row["command"][1]<=-.025)]
        assert [row["native_tick"] for row in specs] == [0,2825,4900]
        results = {phase: check(phase,dense,saved,exact,fixed,crossing,terrain,base,specs) for phase in CONDS}
        (OUT/"drive").mkdir()
        with (OUT/"drive/RESULT.json").open("x") as stream:
            json.dump({"conditions":results, "new_physical_steps":0, "new_formal_outcomes":0,
                "passing": all(row["admitted"] for result in results.values()
                               for rows in result.values() for row in rows)}, stream, indent=2, allow_nan=False)
            stream.write("\n")


if __name__ == "__main__":
    main()
