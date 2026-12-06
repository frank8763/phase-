"""Freeze the single modeled east partition and actual control-equivalent prefix."""
from datetime import datetime,timezone
import importlib.util
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP,RUNS = ROOT/"experiments",ROOT/"runs"
OUT = RUNS/HERE.name
WAVE = "phase-v2571-vertical-east-matched-short-suffix"
COMMITTED=RUNS/"v2567_vertical_east_committed_suffix"
SUPPLEMENT=RUNS/"v2569_vertical_east_pointwise_authority"
PRIOR = RUNS/"v2549_vertical_full_stop_reference"
REFERENCE = RUNS/"v2551_vertical_common_full_stop_departure"
OBSERVATION = REFERENCE
SCREEN = RUNS/"v2556_vertical_stopped_lane_readback"
CONTRAST = RUNS/"v2558_vertical_restart_refusal_contrast"
LATER = RUNS/"v2560_vertical_causal_refusal_recovery"
LATEST = RUNS/"v2564_vertical_stopped_suffix_windows"
PARTITION = RUNS/"v2566_vertical_stop_knot_partitions"
STATIC = RUNS/"v2519_heldout_layout_extension_four_methods"
PATH = STATIC/"vertical_offset_corridor/REFERENCE/drive"
ORACLE = RUNS/"v2546_vertical_phase_departure_windows/drive/RESULT.json"
PHASES = ("horizontal_east_limit","horizontal_west_limit")
KEY = PHASES[0]
CHECKPOINTS = ()
WAIT_SECONDS = 97
STOP = 2200
FLOOR = .24353421020226934


def load(path,name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0)=={5}
    os.chdir(ROOT)
    closed=load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PRIOR,REFERENCE,LATER,PARTITION,COMMITTED,SUPPLEMENT):
        assert (scope/"QUEUE.once").is_file()
        closed(scope)
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    helper=load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    binder=load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer=load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze=load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT,helper.HERE,helper.WAVE=OUT,HERE,WAVE
    record=base.record
    token=record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    old=LATER/KEY/"drive"
    old_closure=helper.receipt("phase-v2560-vertical-causal-refusal-recovery-horizontal-east-limit")
    frozen=LATER/"SOURCE_READBACK.json"
    binder.bound_git(base,frozen,old_closure)
    raw=base.read(frozen)["files"].copy()
    sources=[frozen,old_closure,*(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py","audit.py")),
             *(EXP/name for name in (
                 "v2560_vertical_causal_refusal_recovery/run.py",
                 "v2551_vertical_common_full_stop_departure/run.py",
                 "v2551_vertical_common_full_stop_departure/audit.py",
                 "v2565_vertical_suffix_control_qualification/run.py",
                 "v2564_vertical_stopped_suffix_windows/run.py",
                 "v2561_vertical_causal_departure_windows/run.py",
                 "v2361_crossing_periodic_constraint_tube/tube.py",
                 "v1044_curvature_speed_prediction/model.py",
             ))]
    for name in ("RESULT.json","REPLAY.json","TRAJECTORY_AUDIT.json","CAUSAL_AUDIT.json",
                 "MATCHED_PREFIX.jsonl","RESTART_CERTIFICATES.jsonl"):
        path=old/name
        binder.bound_git(base,path,old_closure)
        sources.append(path)
    assert base.read(old/"RESULT.json")["physical_steps"]==13715
    assert base.read(old/"REPLAY.json")["passed"] and base.read(old/"CAUSAL_AUDIT.json")["passed"]
    old_index=indexer.indexed_members(base,old_closure,token)
    for name in ("NATIVE_TRACE.npz","INITIAL_STATE.npz","SETUP.json","SENSORS.json.gz","CONTACTS.json.gz"):
        path=old/"vehicle"/name
        relative=str(path.relative_to(ROOT))
        assert binder.digest(record,path)==old_index[relative]
        raw[relative]=old_index[relative]
    receipt=helper.receipt("phase-v2566-vertical-stop-knot-partitions-readout")
    result=PARTITION/"drive/RESULT.json"
    binder.bound_git(base,result,receipt)
    sources.extend((result,receipt))
    cells=base.read(result)["conditions"]
    assert cells[KEY]["selected"]["knots_native"]==[0,3400,6800,6884]
    assert cells[KEY]["start_brake"]["admitted"] and not cells[PHASES[1]]["start_brake"]["admitted"]
    model_index=indexer.indexed_members(base,receipt,token)
    plan=PARTITION/"drive"/(KEY+"_MODELED_PLAN.npz")
    relative=str(plan.relative_to(ROOT))
    assert binder.digest(record,plan)==cells[KEY]["plan_sha256"]==model_index[relative]
    raw[relative]=model_index[relative]
    accepted=SUPPLEMENT/"drive/RESULT.json"
    accepted_receipt=helper.receipt("phase-v2569-vertical-east-pointwise-authority-supplemental-audit")
    binder.bound_git(base,accepted,accepted_receipt)
    assert base.read(accepted)["supplemental_strict_arrival_evidence"]
    original=COMMITTED/"SUMMARY/drive/RESULT.json"
    original_receipt=helper.receipt("phase-v2567-vertical-east-committed-suffix-summary")
    binder.bound_git(base,original,original_receipt)
    assert base.read(original)["conditions"][KEY]["classification"]=="technical_censor"
    sources.extend((accepted,accepted_receipt,original,original_receipt))
    assert all(p.is_file() for p in sources)
    once=OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)
    remote=OUT/"SOURCE_READBACK.json"
    freeze(base,record,sources,"Freeze east same-root five-step comparator and original long-run evidence",remote,raw)
    gate,saved=ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        log=helper.invoke(base,"horizontal-east-limit","capture",1800)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    scope=OUT/KEY
    drive=scope/"drive"
    evidence=[p for name in ("MATCHED_PREFIX.jsonl","RESTART_CERTIFICATES.jsonl","SEGMENTS.jsonl","CAUSAL_AUDIT.json")
              if (p:=drive/name).is_file()]
    owner=OUT/"OWNED_CHILD"
    receipt=helper.publish(base,"east-physical",scope,[*sources,remote,log,*evidence,*([owner] if owner.is_file() else [])])
    if (drive/"RESULT.json").is_file():
        for name in ("RESULT","REPLAY","INDEPENDENT_AUDIT","CAUSAL_AUDIT","TRAJECTORY_AUDIT"):
            proof=drive/(name+".json")
            binder.bound_git(base,proof,receipt)
            assert base.read(proof)["passed"]
        east=base.read(drive/"RESULT.json")
    else:
        east={"classification":"technical_censor","physical_steps":base.read(drive/"FAILURE.json").get("physical_steps")}
    east["release_id"]=base.read(receipt)["release_id"]
    summary=OUT/"SUMMARY"
    (summary/"drive").mkdir(parents=True)
    record.save(summary/"drive/RESULT.json",record.transport.encoded({
        "conditions":{KEY:east,PHASES[1]:{"classification":"unexecuted","physical_steps":0,
                                        "reason":"initial_brake_refused_in_partition"}},
        "new_formal_outcomes":0,
    }))
    report=helper.publish(base,"summary",summary,[once,remote,receipt])
    binder.bound_git(base,summary/"drive/RESULT.json",report)


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
