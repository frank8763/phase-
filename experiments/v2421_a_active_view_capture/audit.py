"""Independently verify every active and reserved physical command span."""
import gzip
import math
from pathlib import Path
import sys

import numpy as np

import run


def main(scope):
    source = scope / "vehicle"
    setup = run.ref.read(source / "SETUP.json")
    task = run.ref.read(run.OUT / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    commands = run.ref.read(source / "BODY_COMMANDS.json")
    with gzip.open(source / "SENSORS.json.gz", "rt") as stream:
        packets = run.json.load(stream)
    with np.load(source / "NATIVE_TRACE.npz", allow_pickle=False) as saved, np.load(
        source / "INITIAL_STATE.npz", allow_pickle=False,
    ) as initial:
        traces = {key: saved[key] for key in saved.files}
        before = initial["state"]
    replay = run.load(run.EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = run.load(run.EXP / "v2385_shifted_certificates_attribution/screen.py")
    vehicle = replay.SavedVehicle(traces, before, packets, commands, setup)
    vehicle.adapter = exact.exact_adapter(run.ref, setup)
    actor = setup["actor"]
    actual_actor = exact.actor_at(actor, traces["time"])
    assert np.max(abs(actual_actor-traces["mocap_pos"][:,0,:2])) <= 1e-7
    q = traces["qpos"]
    yaw = np.arctan2(2*(q[:,3]*q[:,6]+q[:,4]*q[:,5]),1-2*(q[:,5]**2+q[:,6]**2))
    assert float(traces["clearance"].min()) >= .15-1e-8
    assert float(traces["self_margin"].min()) >= -1e-10
    spans = []

    def audit(begin, end, origin, proof, states, lo, hi):
        assert not spans or spans[-1]["end"] == begin
        assert end > begin
        truth = exact.actor_at(actor, packets[origin//5]["time"]+.01*np.arange(len(states)))
        excess = np.min(np.max(np.maximum(lo-truth[:,None,:],truth[:,None,:]-hi),axis=2),axis=1)
        saved = states[begin-origin+1:end-origin+1,:3]
        angle = yaw[begin:end]-saved[:,2]
        deviation = np.linalg.norm(q[begin:end,:2]-saved[:,:2],axis=1) + math.hypot(.44,.375)*abs(np.arctan2(np.sin(angle),np.cos(angle)))
        excess_m = max(0.,float(excess.max()))
        reserve = min(proof["actor_m"],proof["static_m"])-.15-float(deviation.max())
        assert excess_m<=1e-7 and reserve>=0.
        spans.append({"start":begin,"end":end,"forecast_excess_m":excess_m,
                      "certified_reserve_m":reserve,"source_root_native":origin})

    audit_scope = scope / "AUDIT_RECONSTRUCTION"
    audit_scope.mkdir()
    normal, termination = run.execute(vehicle, run.dense.Gate(setup), audit_scope, task, audit)
    assert (audit_scope/"ACTIVE_OBSERVATION.jsonl").read_bytes()==(scope/"ACTIVE_OBSERVATION.jsonl").read_bytes()
    counts = run.ref.read(scope/"CAPABILITY_SUMMARY.json")
    assert vehicle.count==len(commands)==counts["actual_native"]==normal+run.STOP
    assert counts["bad_contacts"]==0 and spans[-1]["end"]==vehicle.count
    assert all(row[1:3]==[0.,0.] and not row[5] for row in commands[normal:])
    assert run.dense.online.rules.settled(traces["qvel"][-run.dense.online.rules.SETTLED_WINDOW:])
    run.dense.online.branch.write(scope/"TRAJECTORY_AUDIT.json",{
        "passed":True,"full_stop_native":run.STOP,"normal_native":normal,"actual_native":vehicle.count,
        "end_reason":termination,"records_exact_and_truth_offline_only":True,"verified_spans":spans,
    })


if __name__=="__main__":
    main(Path(sys.argv[1]))
