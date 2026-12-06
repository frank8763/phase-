"""Evaluate an unchanged steering request across a frozen duration bank."""
import gzip
import hashlib
import json
import os
from types import SimpleNamespace

import numpy as np

from dispatch import ANCHOR,EXP,KEY,OUT,ROOT,STATIC,load

ROOT_NATIVE=6060
STOP=2200
BANK=(5,100,250,500,1000,1500,2100)
FLOOR=.24353421020226934


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    dense=load(EXP/"v2390_dense_causal_prospective/run.py")
    fixed=load(EXP/"v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT=STATIC
    guard=load(EXP/"v2305_crossing_brake/screen.py")
    saved=load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    refine=load(EXP/"v2534_heldout_dynamic_refusal_contractor/run.py")
    from adaptive import union_belief
    from policy import motion_tracker

    source=ANCHOR/KEY/"drive"
    vehicle=source/"vehicle"
    with base.locks():
        for name,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected,name
        setup,commands=(base.read(vehicle/k) for k in ("SETUP.json","BODY_COMMANDS.json"))
        with gzip.open(vehicle/"SENSORS.json.gz","rt") as f:
            scans=json.load(f)[:ROOT_NATIVE//5+1]
        with np.load(vehicle/"NATIVE_TRACE.npz",allow_pickle=False) as data,np.load(
            vehicle/"INITIAL_STATE.npz",allow_pickle=False,
        ) as initial:
            trace={key:data[key] for key in ("qpos","qvel","ctrl")}
            state=initial["state"]
        assert [r["native_tick"] for r in scans]==list(range(0,ROOT_NATIVE+1,5))
        public={k:setup[k] for k in ("known","actuator_ids","limits","slew_per_second","dt")}
        measured=saved.SavedVehicle(trace,state,scans,commands,public)
        measured.adapter=exact.exact_adapter(dense.ref,public)
        for r in commands[:ROOT_NATIVE]:
            measured.step(r[1],r[2],r[5])
        gate=dense.ref.GATES["RP-CCR-AXIS"](public)
        history=[]
        for packet in scans:
            gate.observe({key:packet[key] for key in ("native_tick","time","xy","yaw","ranges")})
            if gate.estimate is not None and packet["native_tick"]%50==0:
                cells=np.asarray(gate.estimate["outer_state_cells"])
                history.append((packet["time"],cells[:,0,1].min(),cells[:,1,1].max()))
        clock=scans[-1]["time"]
        horizon=np.arange(BANK[-1]+STOP+1)*.01
        cells=np.asarray(gate.estimate["outer_state_cells"])
        lo,hi=union_belief.future_cells(cells,horizon)
        lo[:,:,0]=cells[None,:,0,0]
        hi[:,:,0]=cells[None,:,1,0]
        verified=gate.bundle()
        assert np.array_equal(lo[:2301],verified["lo"]) and np.array_equal(hi[:2301],verified["hi"])
        baseline={**verified,"lo":lo,"hi":hi}
        contracted=refine.intersect(baseline,refine.periodic.bounds([h for h in history if h[0]>=clock-40.],clock+horizon))
        journal=json.loads((source/"RESTART_CERTIFICATES.jsonl").read_text().splitlines()[0])
        assert journal["tick"]==ROOT_NATIVE and journal["certificate"]["admitted"]
        command=journal["certificate"]["request"]
        prod=fixed.ProductionGate(public)
        root=fixed.live_origin(measured,clock)
        code,proof0,predicted,initial=prod.trace(root,*command,capture=True)
        assert code==0 and np.isfinite(predicted).all()
        original_geometry=(prod.rectangles,len(prod.rectangles),prod.circles,len(prod.circles))
        # True actor samples are first used only by the following audit, never by the two estimators.
        truth=exact.actor_at(setup["actor"],clock+horizon)
        trials=[]
        for length in BANK:
            predictor=fixed.prediction.Predictor(prod.setup,initial,fixed.rpccr_pose.PARAMETERS)
            predictor.adapter=exact.exact_adapter(SimpleNamespace(PRODUCTION=fixed.production),public)
            predictor.adapter.last=np.asarray(initial["last_ctrl"]).copy()
            predictor.adapter.integral=initial["integral"]
            states=[np.asarray(initial["state"]).copy()]
            controls=[]
            for i in range(length+STOP):
                motion=command if i<length else (0.,0.)
                body,control=predictor.step(*motion)
                states.append(np.asarray(body).copy())
                controls.append(np.asarray(control).copy())
            states,controls=np.asarray(states),np.asarray(controls)
            if length==5:
                error=float(np.max(abs(np.column_stack((states[1:],controls))-predicted)))
                assert error<=1e-8,error
            lower,upper=np.asarray(public["limits"]).T
            rate=np.asarray(public["slew_per_second"])*.01
            legal=bool(np.isfinite(states).all() and np.isfinite(controls).all() and
                (np.max(abs(states[:,3:6]),axis=0)<=[.13,.03,.16]).all() and
                (controls>=lower-1e-10).all() and (controls<=upper+1e-10).all() and
                (abs(np.diff(np.vstack((initial["last_ctrl"],controls)),axis=0))<=rate+1e-10).all() and
                np.linalg.norm(states[-50:,3:5],axis=1).max()<=.03 and abs(states[-50:,[5,7]]).max()<=.03)
            poses=states[:,:3]
            static=np.array([prod.lib.static_pose(*pose,*original_geometry) for pose in poses])
            if length==5:
                assert abs(float(static.min())-min(proof0[:2]))<=1e-9
            row={"movement_native":length,"brake_native":STOP,"legal":legal,"static_lower_m":float(static.min()),
                 "output_pose_delta_m":float(np.linalg.norm(poses[length,:2]-poses[0,:2])),"tubes":{}}
            for label,forecast in (("original",baseline),("periodic_history",contracted)):
                if forecast is None:
                    row["tubes"][label]={"available":False}
                    continue
                n=len(poses)
                low,high=(forecast[k][:n] for k in ("lo","hi"))
                dynamic=guard.dynamic_lower(motion_tracker,gate.footprint,poses,low,high)-.002
                gap=float(np.maximum(low-truth[:n,None],truth[:n,None]-high).max(axis=2).min(axis=1).max())
                bound=float(dynamic.min())
                row["tubes"][label]={"available":True,"actor_lower_m":bound,"actor_gap_m":max(0.,gap),
                    "qualified":bool(legal and min(bound,row["static_lower_m"])>=FLOOR and gap<=1e-7)}
                if length==5 and label=="original":
                    old=journal["certificate"]
                    assert abs(float(dynamic[:6].min())-old["actor_motion_m"])<=1e-8
                    assert abs(float(dynamic[6:].min())-old["actor_stop_m"])<=1e-8
            trials.append(row)
        (OUT/"drive").mkdir()
        with (OUT/"drive/RESULT.json").open("x") as f:
            json.dump({"root":ROOT_NATIVE,"command":command,"cpp_predictor_equivalence_max_error":error,
                       "trials":trials,"new_physical_steps":0,"new_formal_outcomes":0},f,indent=2,allow_nan=False)
            f.write("\n")


if __name__=="__main__":
    main()
