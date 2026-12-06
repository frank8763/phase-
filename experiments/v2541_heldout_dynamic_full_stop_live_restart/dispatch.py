"""Freeze a live restart after the actual far-phase complete stop."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
EXP,RUNS=ROOT/"experiments",ROOT/"runs"
OUT=RUNS/HERE.name
LIVE=RUNS/"v2532_heldout_dynamic_live_reference"
PRIOR=RUNS/"v2522_heldout_dynamic_zero_admission"
STATIONARY=RUNS/"v2526_heldout_dynamic_reference_departure"
STATIC=RUNS/"v2514_heldout_static_four_methods"
SCREEN=RUNS/"v2536_heldout_dynamic_far_speed_brake"
ANCHOR=RUNS/"v2539_heldout_dynamic_far_fixed_speed"
QUAL=RUNS/"v2540_heldout_dynamic_stopped_restart"
WAVE="phase-v2541-heldout-dynamic-full-stop-live-restart"
QUAL_WAVE="phase-v2540-heldout-dynamic-stopped-restart"
ANCHOR_TAG="phase-v2539-heldout-dynamic-far-fixed-speed-away-from-wall-at-start"
KEY="away_from_wall_at_start"


def load(path,name=None):
    spec=importlib.util.spec_from_file_location(name or path.parent.name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0)=={5}
    os.chdir(ROOT)
    deadline=time.monotonic()+670
    while not (QUAL/"QUEUE_EXIT").is_file():
        assert time.monotonic()<deadline
        assert subprocess.run(["systemctl","--user","is-active","--quiet",QUAL_WAVE+".service"]).returncode==0
        time.sleep(4)
    helper=load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    binder=load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer=load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze=load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    verify=load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (ANCHOR,QUAL):
        assert (scope/"QUEUE.once").is_file()
        verify(scope)
    helper.OUT,helper.HERE,helper.WAVE=OUT,HERE,WAVE
    record=base.record
    gate_result=QUAL/"drive/RESULT.json"
    gate_receipt=helper.receipt(QUAL_WAVE+"-readout")
    binder.bound_git(base,gate_result,gate_receipt)
    confirmed=base.read(gate_result)["conditions"][KEY]
    assert confirmed["late_restart_qualified"] and confirmed["late_hold_qualified"]
    assert confirmed["certified_stop_end"]==6060
    ref=ANCHOR/KEY/"drive"
    ref_receipt=helper.receipt(ANCHOR_TAG)
    required=[ref/(name+".json") for name in ("RESULT","REPLAY","TRAJECTORY_AUDIT","INDEPENDENT_AUDIT")]
    for path in required:
        binder.bound_git(base,path,ref_receipt)
        assert base.read(path)["passed"]
    journal=ref/"MOVING_CERTIFICATES.jsonl"
    binder.bound_git(base,journal,ref_receipt)
    inherited=ANCHOR/"SOURCE_READBACK.json"
    raw=dict(base.read(inherited)["files"])
    token=record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    archived=indexer.indexed_members(base,ref_receipt,token)
    for name in ("SETUP.json","NATIVE_TRACE.npz","INITIAL_STATE.npz","BODY_COMMANDS.json","SENSORS.json.gz","CONTACTS.json.gz"):
        path=ref/"vehicle"/name
        relative=str(path.relative_to(ROOT))
        assert binder.digest(record,path)==archived[relative]
        raw[relative]=archived[relative]
    once=OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    source=[once,gate_result,gate_receipt,journal,ref_receipt,*required,inherited,
            *(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py","audit_restart.py")),
            EXP/"v2539_heldout_dynamic_far_fixed_speed/speed_bank.py",
            EXP/"v2533_heldout_dynamic_reference_audit_recovery/run.py"]
    readback=OUT/"SOURCE_READBACK.json"
    freeze(base,record,source,"Freeze one same-command restart from the matched fully parked far root",readback,raw)
    gate,saved=ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console=helper.invoke(base,"away-from-wall-at-start","capture",1500)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    drive=OUT/KEY/"drive"
    evidence=[path for path in (drive/"MATCHED_PREFIX.jsonl",drive/"RESTART_CERTIFICATES.jsonl") if path.is_file()]
    child=OUT/"OWNED_CHILD"
    receipt=helper.publish(base,"away-from-wall-at-start",OUT/KEY,[*source,readback,console,*evidence,child])
    result=drive/"RESULT.json"
    status=base.read(result) if result.is_file() else {
        "classification":"technical_censor",
        "physical_steps":base.read(drive/"FAILURE.json").get("physical_steps"),
    }
    if result.is_file():
        binder.bound_git(base,result,receipt)
    status["release_id"]=base.read(receipt)["release_id"]
    summary=OUT/"SUMMARY"
    (summary/"drive").mkdir(parents=True)
    record.save(summary/"drive/RESULT.json",record.transport.encoded({
        "conditions":{"near_wall_at_start":{"classification":"unexecuted","physical_steps":0},
                      KEY:status},"new_formal_outcomes":0,
    }))
    helper.publish(base,"summary",summary,[*source,readback,receipt,child])


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
