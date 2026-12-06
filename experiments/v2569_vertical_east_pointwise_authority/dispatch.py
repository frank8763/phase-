"""Verify and preserve the original censored physical tape before a supplemental audit."""
from datetime import datetime,timezone
import importlib.util
import os
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
EXP,RUNS=ROOT/"experiments",ROOT/"runs"
OUT=RUNS/HERE.name
WAVE="phase-v2569-vertical-east-pointwise-authority"
PRIOR=RUNS/"v2549_vertical_full_stop_reference"
REFERENCE=RUNS/"v2551_vertical_common_full_stop_departure"
OBSERVATION=REFERENCE
SCREEN=RUNS/"v2556_vertical_stopped_lane_readback"
CONTRAST=RUNS/"v2558_vertical_restart_refusal_contrast"
LATER=RUNS/"v2560_vertical_causal_refusal_recovery"
LATEST=RUNS/"v2564_vertical_stopped_suffix_windows"
PARTITION=RUNS/"v2566_vertical_stop_knot_partitions"
SOURCE=RUNS/"v2567_vertical_east_committed_suffix"
STATIC=RUNS/"v2519_heldout_layout_extension_four_methods"
PATH=STATIC/"vertical_offset_corridor/REFERENCE/drive"
ORACLE=RUNS/"v2546_vertical_phase_departure_windows/drive/RESULT.json"
PHASES=("horizontal_east_limit","horizontal_west_limit")
KEY=PHASES[0]
CHECKPOINTS=()
WAIT_SECONDS=97
STOP=2200
FLOOR=.24353421020226934


def load(path,name=None):
    spec=importlib.util.spec_from_file_location(name or path.parent.name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0)=={5}
    os.chdir(ROOT)
    closed=load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (SOURCE,PARTITION):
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
    drive=SOURCE/KEY/"drive"
    receipt=helper.receipt("phase-v2567-vertical-east-committed-suffix-east-physical")
    summary_receipt=helper.receipt("phase-v2567-vertical-east-committed-suffix-summary")
    summary=SOURCE/"SUMMARY/drive/RESULT.json"
    binder.bound_git(base,summary,summary_receipt)
    assert base.read(summary)["conditions"][KEY]["classification"]=="technical_censor"
    assert base.read(summary)["conditions"][KEY]["physical_steps"]==22799
    assert not (drive/"RESULT.json").exists()
    old_freeze=SOURCE/"SOURCE_READBACK.json"
    parents=[old_freeze,SOURCE/"horizontal-east-limit-capture.console",
             *(drive/name for name in ("FAILURE.json","REPLAY.json","INDEPENDENT_AUDIT.json",
                                       "MATCHED_PREFIX.jsonl","RESTART_CERTIFICATES.jsonl","SEGMENTS.jsonl"))]
    for path in parents:
        binder.bound_git(base,path,receipt)
    assert base.read(drive/"REPLAY.json")["passed"] and base.read(drive/"REPLAY.json")["replay_native"]==22799
    source=base.read(old_freeze)["files"].copy()
    index=indexer.indexed_members(base,receipt,token)
    for name in ("SETUP.json","INITIAL_STATE.npz","NATIVE_TRACE.npz","BODY_COMMANDS.json","SENSORS.json.gz","CONTACTS.json.gz"):
        file=drive/"vehicle"/name
        relative=str(file.relative_to(ROOT))
        assert binder.digest(record,file)==index[relative],relative
        source[relative]=index[relative]
    sources=[summary,summary_receipt,receipt,*parents,*(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py")),
             EXP/"v2567_vertical_east_committed_suffix/run.py",EXP/"v2567_vertical_east_committed_suffix/audit.py",
             EXP/"v2551_vertical_common_full_stop_departure/audit.py"]
    assert all(p.is_file() for p in sources)
    once=OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)
    remote=OUT/"SOURCE_READBACK.json"
    freeze(base,record,sources,"Freeze unchanged east drive and independent native-point clearance audit",remote,source)
    gate,saved=ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        log=helper.invoke(base,"east","audit",720)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner=OUT/"OWNED_CHILD"
    extra=[p for p in (OUT/"drive/NATIVE_RESERVES.json",) if p.is_file()]
    closure=helper.publish(base,"supplemental-audit",OUT,[*sources,remote,log,*extra,*([owner] if owner.is_file() else [])])
    binder.bound_git(base,OUT/"drive/RESULT.json",closure)


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
