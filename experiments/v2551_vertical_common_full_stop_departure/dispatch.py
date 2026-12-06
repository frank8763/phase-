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
WAVE="phase-v2551-vertical-common-full-stop-departure"
PHASES=("horizontal_east_limit","horizontal_west_limit")


def load(path,name=None):
    spec=importlib.util.spec_from_file_location(name or path.parent.name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0)=={5}
    os.chdir(ROOT)
    deadline=time.monotonic()+850
    while not (PRIOR/"QUEUE_EXIT").is_file():
        assert time.monotonic()<deadline
        assert subprocess.run(["systemctl","--user","is-active","--quiet",PRIOR_WAVE+".service"]).returncode==0
        time.sleep(4)
    control=["systemctl","--user","is-active","--quiet",PRIOR_WAVE+".service"]
    while subprocess.run(control).returncode==0:
        assert time.monotonic()<deadline
        time.sleep(2)
    failed=RUNS/"v2550_vertical_moving_reference_after_full_stop"
    assert (failed/"QUEUE_EXIT").read_text().strip()=="1" and not (failed/"OWNED_CHILD").exists()
    helper=load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    binder=load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer=load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze=load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    helper.OUT,helper.HERE,helper.WAVE=OUT,HERE,WAVE
    record=base.record
    gate=PRIOR/"SUMMARY/drive/RESULT.json"
    receipt=helper.receipt(PRIOR_WAVE+"-summary")
    binder.bound_git(base,gate,receipt)
    states=base.read(gate)["conditions"]
    assert set(states)==set(PHASES)
    build=STATIC/"BUILD.json"
    binary=ROOT/base.read(build)["binary_path"]
    source=[gate,receipt,build,binary,failed/"QUEUE.once",failed/"QUEUE_EXIT",OUT/"V2550_NO_PHYSICAL.console", *(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py","audit.py")),
            EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py",
            EXP/"v2522_heldout_dynamic_zero_admission/run.py",
            EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py",
            EXP/"v2533_heldout_dynamic_reference_audit_recovery/run.py"]
    raw={}
    token=record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    eligible=[]
    for key,state in states.items():
        if state["qualification"]!="admitted":
            continue
        eligible.append(key)
        label=key.replace("_","-")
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
    freeze(base,record,source,"Freeze common 2200-step departure on both vertical dynamic phases",readback,raw)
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
                extras=[path] if path.is_file() else []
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
