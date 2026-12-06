"""Bind the original east refuge and one new full physical observation block."""
from datetime import datetime,timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
EXP,RUNS=ROOT/"experiments",ROOT/"runs"
OUT=RUNS/HERE.name
WAVE="phase-v2591-vertical-east-extra-observation"
PRIOR=RUNS/"v2549_vertical_full_stop_reference"
REFERENCE=RUNS/"v2551_vertical_common_full_stop_departure"
SCREEN=RUNS/"v2570_vertical_upstream_refuge_readback"
PREVIOUS=RUNS/"v2590_vertical_reserved_east_departure_windows"
ANCHOR=RUNS/"v2587_vertical_east_actual_upstream_refuge"
WEST=RUNS/"v2572_vertical_west_actual_upstream_refuge"
TRANSFER=RUNS/"v2580_vertical_reserved_route_dynamic_transfer"
STATIC=RUNS/"v2519_heldout_layout_extension_four_methods"
PHASES=("horizontal_east_limit","horizontal_west_limit")
KEY=PHASES[0]
ROOT_NATIVE=4315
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
    deadline=time.monotonic()+420
    while not (PREVIOUS/"QUEUE_EXIT").is_file():
        assert time.monotonic()<deadline,"V2590 remains open at the east launch deadline"
        assert subprocess.run(["systemctl","--user","is-active","--quiet",
            "phase-v2590-vertical-reserved-east-departure-windows.service"]).returncode==0
        time.sleep(10)
    for scope in (PRIOR,REFERENCE,SCREEN,PREVIOUS,WEST,TRANSFER,ANCHOR):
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
    sources=[*(HERE/n for n in ("PROTOCOL.md","dispatch.py","run.py","audit.py")),
             *(EXP/n for n in (
                 "v2551_vertical_common_full_stop_departure/run.py",
                 "v2551_vertical_common_full_stop_departure/audit.py",
                 "v2572_vertical_west_actual_upstream_refuge/audit.py",
                 "v2522_heldout_dynamic_zero_admission/run.py",
                 "v2352_online_entry_trace_validation/screen.py",
                 "v2385_shifted_certificates_attribution/screen.py",
             ))]
    raw={}

    def bind(tag,paths,folder=None,names=()):
        receipt=helper.receipt(tag)
        sources.append(receipt)
        for path in paths:
            binder.bound_git(base,path,receipt)
            sources.append(path)
        if folder is not None:
            indexed=indexer.indexed_members(base,receipt,token)
            for name in names:
                file=folder/name
                relative=str(file.relative_to(ROOT))
                assert indexed[relative]==binder.digest(record,file),relative
                raw[relative]=indexed[relative]

    windows=PREVIOUS/"drive/RESULT.json"
    bind("phase-v2590-vertical-reserved-east-departure-windows-readout",(windows,))
    root,=[row for row in base.read(windows)["roots"] if row["actual_stopped_native"]==10915]
    assert root["methods"]["periodic_history"]["causal_candidates_verified_for_coverage"]==list(range(8,23))
    original=ANCHOR/KEY/"drive"
    names=("RESULT.json","REPLAY.json","CAUSAL_AUDIT.json","TRAJECTORY_AUDIT.json","REFUGE_CERTIFICATES.jsonl")
    bind("phase-v2587-vertical-east-actual-upstream-refuge-east-refuge",
         tuple(original/name for name in names),original/"vehicle",
         ("NATIVE_TRACE.npz","SENSORS.json.gz","CONTACTS.json.gz","INITIAL_STATE.npz","SETUP.json"))
    assert base.read(original/"RESULT.json")["actual_native"]==10915
    matched=WEST/PHASES[1]/"drive/RESULT.json"
    bind("phase-v2572-vertical-west-actual-upstream-refuge-west-refuge",(matched,))
    assert base.read(matched)["complete_refuge_brakes"]==3
    revised=TRANSFER/KEY/"drive"
    bind("phase-v2580-vertical-reserved-route-dynamic-transfer-horizontal-east-limit",
         (revised/"RESULT.json",revised/"REPLAY.json",revised/"TRAJECTORY_AUDIT.json"),
         revised/"vehicle",("NATIVE_TRACE.npz","SENSORS.json.gz","CONTACTS.json.gz"))
    qualify=SCREEN/"drive/RESULT.json"
    bind("phase-v2570-vertical-upstream-refuge-readback-readout",(qualify,))
    evidence=base.read(qualify)
    assert evidence["passed"] and evidence["selected_native"]==ROOT_NATIVE
    assert all(evidence["common_field_equality"].values())
    anchor=PRIOR/KEY/"REFERENCE/drive"
    bind("phase-v2549-vertical-full-stop-reference-horizontal-east-limit-full-stop",
         (PRIOR/KEY/"TASK.json",PRIOR/KEY/"PUBLIC_MAP.json",anchor/"RESULT.json",anchor/"REPLAY.json"),
         anchor/"vehicle",("NATIVE_TRACE.npz","INITIAL_STATE.npz","SETUP.json","SENSORS.json.gz"))
    initial=REFERENCE/KEY/"drive"
    bind("phase-v2551-vertical-common-full-stop-departure-horizontal-east-limit",
         tuple(initial/n for n in ("RESULT.json","REPLAY.json","TRAJECTORY_AUDIT.json","REFERENCE_CERTIFICATES.jsonl")),
         initial/"vehicle",("NATIVE_TRACE.npz","INITIAL_STATE.npz","SETUP.json","SENSORS.json.gz","CONTACTS.json.gz"))
    build=STATIC/"BUILD.json"
    binary=ROOT/base.read(build)["binary_path"]
    assert binder.digest(record,binary)==base.read(build)["binary_sha256"]
    sources.extend((build,binary))
    assert all(p.is_file() for p in sources)
    once=OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)
    remote=OUT/"SOURCE_READBACK.json"
    freeze(base,record,sources,"Freeze the original east observation followed by one more complete public-strip hold",remote,raw)
    gate,saved=ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        log=helper.invoke(base,"horizontal-east-limit","capture",750)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    scope=OUT/KEY
    drive=scope/"drive"
    extras=[p for name in ("APPROACH_CERTIFICATES.jsonl","REFUGE_CERTIFICATES.jsonl","CAUSAL_AUDIT.json")
            if (p:=drive/name).is_file()]
    owner=OUT/"OWNED_CHILD"
    receipt=helper.publish(base,"east-observation",scope,[*sources,remote,log,*extras,*([owner] if owner.is_file() else [])])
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
        "conditions":{KEY:east,PHASES[1]:{"classification":"unexecuted","physical_steps":0}},
        "new_formal_outcomes":0,
    }))
    closure=helper.publish(base,"summary",summary,[once,remote,receipt])
    binder.bound_git(base,summary/"drive/RESULT.json",closure)


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
