"""Test periodic contraction on the same command at the measured near stop."""
import hashlib
import json
import os
from types import SimpleNamespace

import numpy as np

from dispatch import BASELINE,EXP,NEAR,OUT,ROOT,STATIC,load

KEY="near_wall_at_start"
TARGET=6065
parent=load(EXP/"v2540_heldout_dynamic_stopped_restart/run.py")
refinement=load(EXP/"v2534_heldout_dynamic_refusal_contractor/run.py")


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    dense=load(EXP/"v2390_dense_causal_prospective/run.py")
    fixed=load(EXP/"v2326_global_static_bound_allocator/run_fixed.py")
    fixed.OUT=STATIC
    guard=load(EXP/"v2305_crossing_brake/screen.py")
    from policy import motion_tracker
    geometry=SimpleNamespace(GEOMETRY=guard,motion_tracker=motion_tracker)
    saved=load(EXP/"v2352_online_entry_trace_validation/screen.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    original=dense.ref.GATES["RP-CCR-AXIS"]
    inner=parent.steer.evaluate
    new=[]
    source=NEAR/KEY/"drive"

    class History(original):
        def __init__(self,setup):
            super().__init__(setup)
            self.frames=[]

        def observe(self,scan):
            super().observe(scan)
            if self.estimate is not None and scan["native_tick"]%50==0:
                cells=np.asarray(self.estimate["outer_state_cells"])
                self.frames.append((scan["time"],cells[:,0,1].min(),cells[:,1,1].max()))

    dense.ref.GATES["RP-CCR-AXIS"]=History

    def inspect(production,root,command,actor,geometry,forecast):
        baseline,*detail=inner(production,root,command,actor,geometry,forecast)
        if root["native_tick"]==TARGET:
            clock=root["sim_time"]
            from adaptive import TIMES

            history=[row for row in actor.frames if row[0]>=clock-40.]
            narrowed=refinement.intersect(forecast,refinement.periodic.bounds(history,clock+TIMES))
            truth=exact.actor_at(base.read(source/"vehicle/SETUP.json")["actor"],clock+TIMES)
            refined=None
            gap=None
            if narrowed is not None:
                refined,*_=inner(production,root,command,actor,geometry,narrowed)
                assert baseline["trace_sha256"]==refined["trace_sha256"]
                gap=refinement.coverage(narrowed,truth)
            new.append({"command":list(command),"history_frames":len(history),"baseline":baseline,
                        "refined":refined,"baseline_coverage_gap_m":refinement.coverage(forecast,truth),
                        "refined_coverage_gap_m":gap,
                        "qualifies":bool(refined and refined["admitted"] and gap<=1e-7)})
        return baseline,*detail

    parent.steer.evaluate=inspect
    with base.locks():
        for path,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==expected,path
        rebuilt=parent.test(base,dense,fixed,geometry,saved,exact,source)
        original_case=base.read(BASELINE/"drive/RESULT.json")["conditions"][KEY]
        assert rebuilt==original_case
        assert len(new)==2 and rebuilt["certified_stop_end"]==TARGET
        (OUT/"drive").mkdir()
        with (OUT/"drive/RESULT.json").open("x") as stream:
            json.dump({"near_phase_terminal_native":TARGET,"checks":new,
                       "new_physical_steps":0,"new_formal_outcomes":0},stream,indent=2,allow_nan=False)
            stream.write("\n")


if __name__=="__main__":
    main()
