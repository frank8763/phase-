"""Complement the original physical records with independent saved-trace audit."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP,RUNS = ROOT/"experiments",ROOT/"runs"
OUT = RUNS/HERE.name
LIVE = RUNS/"v2532_heldout_dynamic_live_reference"
LIVE_WAVE = "phase-v2532-heldout-dynamic-live-reference"
PRIOR = RUNS/"v2522_heldout_dynamic_zero_admission"
STATIC = RUNS/"v2514_heldout_static_four_methods"
STATIONARY = RUNS/"v2526_heldout_dynamic_reference_departure"
WAVE = "phase-v2533-heldout-dynamic-reference-audit-recovery"
CONDS = ("near_wall_at_start","away_from_wall_at_start")


def load(path,name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+1150
    while not (LIVE/"QUEUE_EXIT").is_file():
        assert time.monotonic()<deadline
        assert subprocess.run(["systemctl","--user","is-active","--quiet",LIVE_WAVE+".service"]).returncode==0
        time.sleep(4)
    load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed(LIVE)
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    binder = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT,helper.HERE,helper.WAVE = OUT,HERE,WAVE
    record = base.record
    result = LIVE/"SUMMARY/drive/RESULT.json"
    summary = helper.receipt(LIVE_WAVE+"-summary")
    binder.bound_git(base,result,summary)
    states = base.read(result)["conditions"]
    frozen = LIVE/"SOURCE_READBACK.json"
    inherited = base.read(frozen)["files"]
    for relative,sha in inherited.items():
        assert binder.digest(record,ROOT/relative)==sha,relative
    source = [result,summary,frozen,*(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py")),
              EXP/"v2532_heldout_dynamic_live_reference/run.py",
              EXP/"v2532_heldout_dynamic_live_reference/moving_audit.py"]
    raw = dict(inherited)
    eligible = []
    token = record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    for key in CONDS:
        if states[key]["classification"]!="technical_censor":
            continue
        scope = LIVE/key/"drive"
        label = key.replace("_","-")
        receipt = helper.receipt(LIVE_WAVE+"-"+label)
        console = LIVE/(label+"-capture.console")
        binder.bound_git(base,console,receipt)
        if "module 'run' has no attribute 'drive'" not in console.read_text():
            continue
        source.extend((console,receipt))
        for name in ("FAILURE.json","REPLAY.json","INDEPENDENT_AUDIT.json","CAPABILITY_SUMMARY.json",
                     "MOVING_CERTIFICATES.jsonl"):
            file = scope/name
            binder.bound_git(base,file,receipt)
            source.append(file)
        assert base.read(scope/"REPLAY.json")["passed"] and base.read(scope/"INDEPENDENT_AUDIT.json")["passed"]
        index = indexer.indexed_members(base,receipt,token)
        for name in ("SETUP.json","INITIAL_STATE.npz","NATIVE_TRACE.npz","SENSORS.json.gz","BODY_COMMANDS.json"):
            path = scope/"vehicle"/name
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record,path)==index[relative]
            raw[relative]=index[relative]
        eligible.append(key)
    once = OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    source.append(once)
    readback=OUT/"SOURCE_READBACK.json"
    freeze(base,record,source,"Recover moving causal audits with scoped imports and immutable physical records",readback,raw)
    gate,held = ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    results={key:{"original":states[key],"recovered_audit":"unexecuted"} for key in CONDS}
    publications=[]
    try:
        for key in eligible:
            label=key.replace("_","-")
            console=helper.invoke(base,label,"recover",480)
            scope=OUT/key
            receipt=helper.publish(base,label,scope,[*source,readback,console,OUT/"OWNED_CHILD"])
            publications.append(receipt)
            recovered=scope/"drive/RESULT.json"
            results[key]["release_id"]=base.read(receipt)["release_id"]
            if recovered.is_file():
                binder.bound_git(base,recovered,receipt)
                results[key]["recovered_audit"]=base.read(recovered)
            else:
                results[key]["recovered_audit"]="audit_failure"
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    aggregate=OUT/"SUMMARY"
    (aggregate/"drive").mkdir(parents=True)
    record.save(aggregate/"drive/RESULT.json",record.transport.encoded({
        "conditions":results,"new_physical_steps":0,"new_formal_outcomes":0,
        "original_technical_censor_ledger_preserved":True,
    }))
    helper.publish(base,"summary",aggregate,[*source,readback,*publications])


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
