"""Verify both measured approach histories and dispatch one saved-root screen."""
from datetime import datetime,timezone
import importlib.util
import os
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
EXP,RUNS=ROOT/"experiments",ROOT/"runs"
OUT=RUNS/HERE.name
WAVE="phase-v2570-vertical-upstream-refuge-readback"
FAILED=RUNS/"v2568_vertical_upstream_refuge_brakes"
REFERENCE=RUNS/"v2551_vertical_common_full_stop_departure"
PREVIOUS=RUNS/"v2567_vertical_east_committed_suffix"
STATIC=RUNS/"v2519_heldout_layout_extension_four_methods"
PHASES=("horizontal_east_limit","horizontal_west_limit")
ROOTS=(4015,4115,4215,4315,4415)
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
    for scope in (REFERENCE,PREVIOUS):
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
    build=STATIC/"BUILD.json"
    binary=ROOT/base.read(build)["binary_path"]
    assert binder.digest(record,binary)==base.read(build)["binary_sha256"]
    sources=[build,binary,*(HERE/n for n in ("PROTOCOL.md","dispatch.py","run.py")),
             *(EXP/n for n in (
                 "v2352_online_entry_trace_validation/screen.py","v2326_global_static_bound_allocator/run_fixed.py",
                 "v2385_shifted_certificates_attribution/screen.py","v2390_dense_causal_prospective/run.py",
             ))]
    failed_receipt=helper.receipt("phase-v2568-vertical-upstream-refuge-brakes-readout")
    failed_console=FAILED/"both-phases-screen.console"
    assert (FAILED/"QUEUE_EXIT").read_text().strip()=="1" and (FAILED/"QUEUE.once").is_file()
    binder.bound_git(base,failed_console,failed_receipt)
    assert "'list' object has no attribute 'tolist'" in failed_console.read_text()
    sources.extend((failed_console,failed_receipt,FAILED/"QUEUE.once",FAILED/"QUEUE_EXIT"))
    raw={}
    for key in PHASES:
        drive=REFERENCE/key/"drive"
        receipt=helper.receipt("phase-v2551-vertical-common-full-stop-departure-"+key.replace("_","-"))
        sources.append(receipt)
        for name in ("RESULT.json","REPLAY.json","TRAJECTORY_AUDIT.json","INDEPENDENT_AUDIT.json",
                     "REFERENCE_CERTIFICATES.jsonl"):
            path=drive/name
            binder.bound_git(base,path,receipt)
            if name.endswith(".json"):
                assert base.read(path)["passed"]
            sources.append(path)
        index=indexer.indexed_members(base,receipt,token)
        for name in ("NATIVE_TRACE.npz","BODY_COMMANDS.json","INITIAL_STATE.npz","SENSORS.json.gz","SETUP.json"):
            path=drive/"vehicle"/name
            relative=str(path.relative_to(ROOT))
            assert binder.digest(record,path)==index[relative],relative
            raw[relative]=index[relative]
    assert all(p.is_file() for p in sources)
    once=OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)
    remote=OUT/"SOURCE_READBACK.json"
    freeze(base,record,sources,"Freeze five shared upstream saved brake roots and the actor strip",remote,raw)
    gate,saved=ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        log=helper.invoke(base,"both-phases","screen",420)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner=OUT/"OWNED_CHILD"
    receipt=helper.publish(base,"readout",OUT,[*sources,remote,log,*([owner] if owner.is_file() else [])])
    binder.bound_git(base,OUT/"drive/RESULT.json",receipt)


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
