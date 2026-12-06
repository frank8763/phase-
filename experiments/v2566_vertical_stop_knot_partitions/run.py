"""Locate full braking knots and a deterministic bounded modeled partition."""
import hashlib
import json
import os

import numpy as np

from dispatch import BASELINE,EXP,FLOOR,LATER,LATEST,OUT,PATH,PHASES,ROOT,STATIC,STOP,load

control = load(EXP/"v2565_vertical_suffix_control_qualification/run.py","fixed_suffix_qualification")
CAPS = (100,500,1000,2100,3400)


def capture_nodes(prod,policy,field,bounds,states,controls,integrals,requests,normal,initial):
    lo,hi = bounds
    indices = set(range(0,normal,control.PREFIX))|{normal}
    indices |= {i for i in range(1,normal) if requests[i]!=requests[i-1]}
    rows = []
    for tick in sorted(indices):
        starting_control = initial["last_ctrl"] if tick==0 else controls[tick-1]
        raw = np.zeros((control.PREFIX+STOP,12))
        metrics = np.zeros(3)
        code = prod.production(np.ascontiguousarray(states[tick]),np.ascontiguousarray(starting_control),
                               float(integrals[tick]),prod.limits,prod.rates,prod.params,
                               prod.rectangles,len(prod.rectangles),prod.circles,len(prod.circles),
                               0.,0.,metrics,raw.ctypes.data)
        assert code==0 and np.isfinite(raw).all()
        poses = np.vstack((states[tick,:3],raw[:STOP,:3]))
        lower,upper = lo[tick:tick+STOP+1],hi[tick:tick+STOP+1]
        moving = policy.motion_tracker.paired_rectangle_clearance(field,poses,(lower+upper)/2,(upper-lower)/2)
        actor_lower = float(moving.min()-control.shared.PADDING)
        static_lower = float(min(metrics[:2])-control.shared.GEOMETRY_PADDING)
        admitted = bool(metrics[2] and min(actor_lower,static_lower)>=FLOOR)
        rows.append({"native":tick,"actor_lower_m":actor_lower,"static_lower_m":static_lower,
                     "legal":bool(metrics[2]),"admitted":admitted})
    return rows


def summarize(rows):
    refusals = [row for row in rows if not row["admitted"]]
    return {"tested":len(rows),"refused":len(refusals),"first_refusal":refusals[0] if refusals else None,
            "worst_lower_m":min(min(row["actor_lower_m"],row["static_lower_m"]) for row in rows)}


def refusal_runs(rows):
    output = []
    i = 0
    while i<len(rows):
        if rows[i]["admitted"]:
            i += 1
            continue
        first = i
        while i<len(rows) and not rows[i]["admitted"]:
            i += 1
        before = rows[first-1]["native"] if first>0 else None
        after = rows[i]["native"] if i<len(rows) else None
        output.append({"first_refused":rows[first]["native"],"last_refused":rows[i-1]["native"],
                       "before_admitted":before,"after_admitted":after,
                       "bracket_native":after-before if before is not None and after is not None else None})
    return output


def partition(rows,cap):
    if not rows[0]["admitted"]:
        return {"cap_native":cap,"qualified":False,"reason":"initial_brake_refused"}
    if not rows[-1]["admitted"]:
        return {"cap_native":cap,"qualified":False,"reason":"terminal_brake_refused"}
    legal = [row["native"] for row in rows if row["admitted"]]
    chain = [legal[0]]
    cursor = 0
    while cursor<len(legal)-1:
        end = cursor+1
        if legal[end]-legal[cursor]>cap:
            return {"cap_native":cap,"qualified":False,"reason":"gap_exceeds_cap",
                    "left_native":legal[cursor],"right_native":legal[end]}
        while end+1<len(legal) and legal[end+1]-legal[cursor]<=cap:
            end += 1
        chain.append(legal[end])
        cursor = end
    return {"cap_native":cap,"qualified":True,"knots_native":chain,"lengths_native":np.diff(chain).tolist()}


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    dense=load(EXP/"v2390_dense_causal_prospective/run.py")
    fixed=load(EXP/"v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT=STATIC
    driver=load(EXP/"v2330_static_terminal_alignment/paired_drive.py")
    axis=load(EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py")
    periodic=load(EXP/"v2361_crossing_periodic_constraint_tube/tube.py")
    saved=load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    import policy
    with base.locks():
        for file,digest in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/file).read_bytes()).hexdigest()==digest,file
        cells=base.read(LATEST/"drive/RESULT.json")["conditions"][LATER.name]
        original=base.read(BASELINE/"drive/RESULT.json")["conditions"]
        commands=base.read(PATH/"vehicle/BODY_COMMANDS.json")
        assert len(commands)==9595+STOP
        out=OUT/"drive"
        out.mkdir()
        results={}
        for key in PHASES:
            captured = {}
            def collect(prod,policy,field,bounds,states,controls,integrals,requests,normal,initial):
                assert not captured
                rows = capture_nodes(prod,policy,field,bounds,states,controls,integrals,requests,normal,initial)
                captured.update(rows=rows,states=states,controls=controls,integrals=integrals,requests=requests,
                                bounds=bounds,normal=normal)
                return summarize(rows)

            previous = control.backups
            control.backups = collect
            try:
                duplicate = control.evaluate(base,dense,fixed,driver,axis,periodic,policy,saved,exact,commands,key,cells[key])
            finally:
                control.backups = previous
            assert duplicate==original[key],key
            mode, = [name for name,v in duplicate["methods"].items() if v["course_and_brake_pass"]]
            row = duplicate["methods"][mode]
            assert row["predicted_pose_arrival"] and duplicate["periodic_actor_coverage_gap_m"]==0.
            rows=captured["rows"]
            assert rows[0]["native"]==0 and rows[-1]["native"]==captured["normal"]
            table=out/(key+"_BRAKE_NODES.json")
            table.write_text(json.dumps(rows,separators=(",",":"),allow_nan=False)+"\n")
            spans=refusal_runs(rows)
            plans=[partition(rows,cap) for cap in CAPS]
            selected=next((p for p in plans if p["qualified"]),None)
            plan_hash=None
            if selected is not None:
                filename=out/(key+"_MODELED_PLAN.npz")
                np.savez_compressed(filename,states=captured["states"],controls=captured["controls"],
                                    integrals=captured["integrals"],requests=captured["requests"],
                                    actor_lower=captured["bounds"][0],actor_upper=captured["bounds"][1])
                plan_hash=hashlib.sha256(filename.read_bytes()).hexdigest()
            results[key]={
                "model_mode":mode,"actual_stopped_native":duplicate["actual_stopped_native"],
                "source_model_control_state_sha256":row["control_state_sha256"],
                "start_brake":rows[0],"terminal_brake":rows[-1],
                "brake_summary":summarize(rows),"refusal_runs":spans,"duration_cap_results":plans,
                "selected":selected,"plan_sha256":plan_hash,"brake_nodes_sha256":hashlib.sha256(table.read_bytes()).hexdigest(),
            }
            print(key,summarize(rows),selected,flush=True)
        (out/"RESULT.json").write_text(json.dumps({
            "passed":True,"conditions":results,"new_physical_steps":0,"new_formal_outcomes":0,
        },indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
