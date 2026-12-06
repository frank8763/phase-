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
PRIOR=RUNS/"v2549_vertical_full_stop_reference"
PRIOR_WAVE="phase-v2549-vertical-full-stop-reference"
STATIC=RUNS/"v2519_heldout_layout_extension_four_methods"
WAVE="phase-v2553-vertical-moving-axis-ablation"
PHASES=("horizontal_east_limit","horizontal_west_limit")
REFERENCE=RUNS/"v2551_vertical_common_full_stop_departure"
REFERENCE_WAVE="phase-v2551-vertical-common-full-stop-departure"
FIRST_BANK=RUNS/"v2552_far_full_stop_commitment_bank"


def load(path,name=None):
    spec=importlib.util.spec_from_file_location(name or path.parent.name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0)=={5}
    os.chdir(ROOT)
    deadline=time.monotonic()+1260
    while not (FIRST_BANK/"QUEUE_EXIT").is_file():
        assert time.monotonic()<deadline
        assert subprocess.run(["systemctl","--user","is-active","--quiet","phase-v2552-far-full-stop-commitment-bank.service"]).returncode==0
        time.sleep(4)
    control=["systemctl","--user","is-active","--quiet","phase-v2552-far-full-stop-commitment-bank.service"]
    while subprocess.run(control).returncode==0:
        assert time.monotonic()<deadline
        time.sleep(2)
    helper=load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    binder=load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer=load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze=load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    helper.OUT,helper.HERE,helper.WAVE=OUT,HERE,WAVE
    record=base.record
    load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed(REFERENCE)
    ref_result=REFERENCE/"SUMMARY/drive/RESULT.json"
    ref_receipt=helper.receipt(REFERENCE_WAVE+"-summary")
    binder.bound_git(base,ref_result,ref_receipt)
    initial=base.read(ref_result)["conditions"]
    gate=PRIOR/"SUMMARY/drive/RESULT.json"
    receipt=helper.receipt(PRIOR_WAVE+"-summary")
    binder.bound_git(base,gate,receipt)
    states=base.read(gate)["conditions"]
    assert set(states)==set(PHASES)
    build=STATIC/"BUILD.json"
    binary=ROOT/base.read(build)["binary_path"]
    source=[gate,receipt,build,binary,ref_result,ref_receipt, *(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py","audit.py","ablation.py")),
            EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py",
            EXP/"v2522_heldout_dynamic_zero_admission/run.py",
            EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py",
            EXP/"v2533_heldout_dynamic_reference_audit_recovery/run.py",
            EXP/"v2551_vertical_common_full_stop_departure/run.py",
            EXP/"v2551_vertical_common_full_stop_departure/audit.py",
            EXP/"v2331_dynamic_axis_ablation/gates.py"]
    raw={}
    token=record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    eligible=[]
    for key,state in states.items():
        if state["qualification"]!="admitted" or not initial[key].get("passed"):
            continue
        eligible.append(key)
        label=key.replace("_","-")
        physical=helper.receipt(REFERENCE_WAVE+"-"+label)
        source.append(physical)
        ref=REFERENCE/key/"drive"
        for name in ("RESULT","REPLAY","INDEPENDENT_AUDIT","TRAJECTORY_AUDIT"):
            artifact=ref/(name+".json")
            binder.bound_git(base,artifact,physical)
            assert base.read(artifact)["passed"]
            source.append(artifact)
        index=indexer.indexed_members(base,physical,token)
        for name in ("BODY_COMMANDS.json","NATIVE_TRACE.npz","SENSORS.json.gz"):
            artifact=ref/"vehicle"/name
            relative=str(artifact.relative_to(ROOT))
            assert binder.digest(record,artifact)==index[relative]
            raw[relative]=index[relative]
        receipt=helper.receipt(PRIOR_WAVE+"-"+label+"-full-stop")
        source.append(receipt)
        directory=PRIOR/key/"REFERENCE/drive"
        for path in (directory/"RESULT.json",directory/"REPLAY.json",directory/"TRAJECTORY_AUDIT.json",
                     PRIOR/key/"TASK.json",PRIOR/key/"PUBLIC_MAP.json"):
            binder.bound_git(base,path,receipt)
            source.append(path)
        members=indexer.indexed_members(base,receipt,token)
        for name in ("SETUP.json","INITIAL_STATE.npz","SENSORS.json.gz","scene_model.mjb","NATIVE_TRACE.npz"):
            path=directory/"vehicle"/name
            relative=str(path.relative_to(ROOT))
            assert binder.digest(record,path)==members[relative]
            raw[relative]=members[relative]
    once=OUT/"QUEUE.once"
    with once.open("x") as f:
        f.write(datetime.now(timezone.utc).isoformat()+"\n")
    source.append(once)
    readback=OUT/"SOURCE_READBACK.json"
    freeze(base,record,source,"Freeze rotated axis memory ablation on both independent physical phases",readback,raw)
    result={key:{"classification":"unexecuted","physical_steps":0} for key in PHASES}
    publications=[]
    gate,saved=ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    if eligible:
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(saved)
        try:
            for key in eligible:
                label=key.replace("_","-")
                log=helper.invoke(base,label,"capture",1500)
                scope=OUT/key
                path=scope/"drive/REFERENCE_CERTIFICATES.jsonl"
                extras=[p for p in (path,scope/"drive/MATCHED_AXIS_PAIR.json") if p.is_file()]
                receipt=helper.publish(base,label,scope,[*source,readback,log,OUT/"OWNED_CHILD",*extras])
                publications.append(receipt)
                closed=scope/"drive/RESULT.json"
                state={"release_id":base.read(receipt)["release_id"]}
                if closed.is_file():
                    for name in ("RESULT","REPLAY","INDEPENDENT_AUDIT","TRAJECTORY_AUDIT"):
                        proof=scope/"drive"/(name+".json")
                        binder.bound_git(base,proof,receipt)
                        assert base.read(proof)["passed"]
                    state.update(base.read(closed))
                    paired=scope/"drive/MATCHED_AXIS_PAIR.json"
                    binder.bound_git(base,paired,receipt)
                    state["pair"]=base.read(paired)
                else:
                    state.update(classification="technical_censor",
                                 physical_steps=base.read(scope/"drive/FAILURE.json").get("physical_steps"))
                result[key]=state
        finally:
            with base.locks():
                assert not gate.exists()
                saved.rename(gate)
    aggregate=OUT/"SUMMARY"
    (aggregate/"drive").mkdir(parents=True)
    record.save(aggregate/"drive/RESULT.json",record.transport.encoded({
        "conditions":result,"new_formal_outcomes":0}))
    helper.publish(base,"summary",aggregate,[*source,readback,*publications])


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
