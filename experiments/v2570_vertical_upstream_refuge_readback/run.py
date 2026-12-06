"""Test public-strip brakes on five real shared approach roots."""
import gzip
import hashlib
import json
import os

import numpy as np

from dispatch import EXP,FLOOR,OUT,PHASES,REFERENCE,ROOT,ROOTS,STATIC,STOP,load

DT=.01
GEOMETRY_PADDING=.002
ACTOR_PADDING=GEOMETRY_PADDING+.5*.08
LOW=np.array([-5.,.8])
HIGH=np.array([5.,1.5])


def digest(array):
    return hashlib.sha256(np.ascontiguousarray(array,dtype="<f8").tobytes()).hexdigest()


def analyze(base,prod_factory,saved,exact,dense,policy,key):
    folder=REFERENCE/key/"drive/vehicle"
    setup,commands=(base.read(folder/name) for name in ("SETUP.json","BODY_COMMANDS.json"))
    with gzip.open(folder/"SENSORS.json.gz","rt") as stream:
        packets=json.load(stream)
    with np.load(folder/"NATIVE_TRACE.npz",allow_pickle=False) as data,np.load(
        folder/"INITIAL_STATE.npz",allow_pickle=False,
    ) as init:
        trace={k:data[k] for k in ("qpos","qvel","ctrl","time")}
        state=init["state"]
    assert [p["native_tick"] for p in packets]==list(range(0,len(commands)+1,5))
    public={k:setup[k] for k in ("known","actuator_ids","limits","slew_per_second","dt")}
    restored=saved.SavedVehicle(trace,state,packets,commands,public)
    restored.adapter=exact.exact_adapter(dense.ref,public)
    fixed,prod=prod_factory(public)
    field=policy.Gate(public).footprint
    center=np.broadcast_to((LOW+HIGH)/2,(STOP+1,2))
    half=np.broadcast_to((HIGH-LOW)/2,(STOP+1,2))
    rows=[]
    clocks=[]
    for tick in ROOTS:
        while restored.count<tick:
            row=commands[restored.count]
            restored.step(row[1],row[2],row[5])
        packet=packets[tick//5]
        clock=packet["time"]
        assert clock==trace["time"][tick-1] and np.array_equal(restored.d.qpos[:2],packet["xy"])
        root=fixed.live_origin(restored,clock)
        code,stats,predicted,initial=prod.trace(root,0.,0.,capture=True)
        assert code==0 and np.isfinite(predicted).all()
        path=np.vstack((initial["state"][:3],predicted[:STOP,:3]))
        actor_lower=float(policy.motion_tracker.paired_rectangle_clearance(field,path,center,half).min()-ACTOR_PADDING)
        static=float(min(stats[:2])-GEOMETRY_PADDING)
        tail=predicted[STOP-50:STOP]
        final_speed=float(np.linalg.norm(tail[:,3:5],axis=1).max())
        settled=final_speed<=.03 and abs(tail[:,[5,7]]).max()<=.03
        rows.append({"native":tick,"root_pose":list(initial["state"][:3]),
                     "root_translation_m_s":float(np.linalg.norm(initial["state"][3:5])),
                     "stopped_pose":path[-1].tolist(),"maximum_terminal_translation_m_s":final_speed,
                     "stop_native":STOP,"static_lower_m":static,"actor_lower_m":actor_lower,
                     "legal":bool(stats[2]),"settled":bool(settled),
                     "state_control_sha256":digest(predicted[:STOP]),
                     "admitted_before_audit":bool(stats[2] and settled and min(static,actor_lower)>=FLOOR)})
        clocks.append(clock)

    # Physical actor truth is consulted only after all predictions have been evaluated.
    for row,clock in zip(rows,clocks,strict=True):
        truth=exact.actor_at(setup["actor"],clock+np.arange(STOP+1)*DT)
        gap=float(max(0.,np.maximum(LOW-truth,truth-HIGH).max()))
        row["actor_coverage_gap_m"]=gap
        row["admitted"]=row["admitted_before_audit"] and gap<=1e-7
    return rows,{k:trace[k][:ROOTS[-1]].copy() for k in ("qpos","qvel","ctrl")},restored.maximum_ctrl_error


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    dense=load(EXP/"v2390_dense_causal_prospective/run.py")
    fixed=load(EXP/"v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT=STATIC
    saved=load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    import policy
    with base.locks():
        for path,digest in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
        values={key:analyze(base,lambda public:(fixed,fixed.ProductionGate(public)),saved,exact,dense,policy,key)
                for key in PHASES}
        one,two=values[PHASES[0]][1],values[PHASES[1]][1]
        same={k:bool(np.array_equal(one[k],two[k])) for k in one}
        common=[tick for i,tick in enumerate(ROOTS) if all(values[k][0][i]["admitted"] for k in PHASES)]
        results={key:{"trials":value[0],"actuator_reconstruction_error":value[2]} for key,value in values.items()}
        (OUT/"drive").mkdir()
        (OUT/"drive/RESULT.json").write_text(json.dumps({
            "passed":True,"conditions":results,"compared_prefix_native":ROOTS[-1],
            "exact_common_prefix_native":ROOTS[-1] if all(same.values()) else None,
            "common_field_equality":same,"common_admitted_native":common,"selected_native":common[-1] if common else None,
            "new_physical_steps":0,"new_formal_outcomes":0,
        },indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
