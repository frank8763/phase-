"""Recover the causal audit without recreating the physical run."""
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
SCREEN=RUNS/"v2534_heldout_dynamic_refusal_contractor"
REFRESH=RUNS/"v2535_heldout_dynamic_live_periodic_refresh"
REFRESH_WAVE="phase-v2535-heldout-dynamic-live-periodic-refresh"
WAVE="phase-v2537-heldout-refresh-audit-recovery"
KEY="near_wall_at_start"


def load(path,name=None):
    info=importlib.util.spec_from_file_location(name or path.parent.name,path)
    module=importlib.util.module_from_spec(info)
    info.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0)=={5}
    os.chdir(ROOT)
    marker=RUNS/"v2536_heldout_dynamic_far_speed_brake/QUEUE_EXIT"
    deadline=time.monotonic()+970
    while not marker.is_file():
        assert time.monotonic()<deadline
        assert subprocess.run(["systemctl","--user","is-active","--quiet",
                               "phase-v2536-heldout-dynamic-far-speed-brake.service"]).returncode==0
        time.sleep(4)
    load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed(REFRESH)
    helper=load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    binding=load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer=load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze=load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT,helper.HERE,helper.WAVE=OUT,HERE,WAVE
    record=base.record
    receipt=helper.receipt(REFRESH_WAVE+"-near-wall-at-start")
    output=REFRESH/KEY/"drive"
    summary=REFRESH/"SUMMARY/drive/RESULT.json"
    summary_receipt=helper.receipt(REFRESH_WAVE+"-summary")
    binding.bound_git(base,summary,summary_receipt)
    failure=output/"FAILURE.json"
    assert base.read(failure)["physical_steps"]==6065
    console=REFRESH/"near-wall-at-start-capture.console"
    assert "load() takes 1 positional argument but 2 were given" in console.read_text()
    paths=[console,*(output/name for name in ("FAILURE.json","REPLAY.json","INDEPENDENT_AUDIT.json",
                                            "MOVING_CERTIFICATES.jsonl","CAPABILITY_SUMMARY.json"))]
    for path in paths:
        binding.bound_git(base,path,receipt)
    freeze_old=REFRESH/"SOURCE_READBACK.json"
    inputs=dict(base.read(freeze_old)["files"])
    token=record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    members=indexer.indexed_members(base,receipt,token)
    for name in ("SETUP.json","NATIVE_TRACE.npz","INITIAL_STATE.npz","SENSORS.json.gz","BODY_COMMANDS.json"):
        path=output/"vehicle"/name
        relative=str(path.relative_to(ROOT))
        assert members[relative]==binding.digest(record,path)
        inputs[relative]=members[relative]
    once=OUT/"QUEUE.once"
    with once.open("x") as f:
        f.write(datetime.now(timezone.utc).isoformat()+"\n")
    source=[once,marker,receipt,summary_receipt,summary,freeze_old,*paths,
            *(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py")),
            EXP/"v2535_heldout_dynamic_live_periodic_refresh/refresh.py",
            EXP/"v2533_heldout_dynamic_reference_audit_recovery/run.py"]
    remote=OUT/"SOURCE_READBACK.json"
    freeze(base,record,source,"Recover independent audit for the physical one-refresh crossing prefix",remote,inputs)
    gate,held=ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        log=helper.invoke(base,"near-wall","recover",480)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    latest=helper.publish(base,"readout",OUT,[*source,remote,log,OUT/"OWNED_CHILD"])
    binding.bound_git(base,OUT/"drive/RESULT.json",latest)


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
