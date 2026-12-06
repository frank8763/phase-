"""Bind the prior fixed model test and its exact inputs for the stop partition."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP,RUNS = ROOT/"experiments",ROOT/"runs"
OUT = RUNS/HERE.name
WAVE = "phase-v2566-vertical-stop-knot-partitions"
OBSERVATION = RUNS/"v2551_vertical_common_full_stop_departure"
LATER = RUNS/"v2560_vertical_causal_refusal_recovery"
LATEST = RUNS/"v2564_vertical_stopped_suffix_windows"
BASELINE = RUNS/"v2565_vertical_suffix_control_qualification"
STATIC = RUNS/"v2519_heldout_layout_extension_four_methods"
PATH = STATIC/"vertical_offset_corridor/REFERENCE/drive"
PRIOR = RUNS/"v2549_vertical_full_stop_reference"
ORACLE = RUNS/"v2546_vertical_phase_departure_windows/drive/RESULT.json"
CHECKPOINTS = ()
PHASES = ("horizontal_east_limit","horizontal_west_limit")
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
    closed = load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PRIOR,LATER,LATEST,BASELINE):
        assert (scope/"QUEUE.once").is_file()
        closed(scope)
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT,helper.HERE,helper.WAVE = OUT,HERE,WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    build = STATIC/"BUILD.json"
    binary = ROOT/base.read(build)["binary_path"]
    assert binder.digest(record,binary)==base.read(build)["binary_sha256"]
    sources = [build,binary,*(HERE/n for n in ("PROTOCOL.md","dispatch.py","run.py")),
               *(EXP/n for n in (
                   "v2564_vertical_stopped_suffix_windows/run.py",
                   "v2561_vertical_causal_departure_windows/run.py",
                   "v2547_vertical_dynamic_native_zero/horizontal_axis.py",
                   "v2390_dense_causal_prospective/run.py",
                   "v2361_crossing_periodic_constraint_tube/tube.py",
                   "v2385_shifted_certificates_attribution/screen.py",
                   "v2352_online_entry_trace_validation/screen.py",
                   "v2326_global_static_bound_allocator/run_fixed.py",
                   "v1044_curvature_speed_prediction/model.py",
                   "v2330_static_terminal_alignment/paired_drive.py",
                   "v2565_vertical_suffix_control_qualification/run.py",
               ))]
    raw = {}

    def bind(tag,files,vehicle=None):
        receipt = helper.receipt(tag)
        sources.append(receipt)
        for file in files:
            binder.bound_git(base,file,receipt)
            sources.append(file)
        if vehicle is not None:
            folder,names = vehicle
            members = indexer.indexed_members(base,receipt,token)
            for name in names:
                file = folder/name
                path = str(file.relative_to(ROOT))
                assert binder.digest(record,file)==members[path],path
                raw[path] = members[path]

    result = LATEST/"drive/RESULT.json"
    bind("phase-v2564-vertical-stopped-suffix-windows-readout",(result,))
    baseline = BASELINE/"drive/RESULT.json"
    bind("phase-v2565-vertical-suffix-control-qualification-readout",(baseline,))
    assert base.read(baseline)["passed"]
    ref_tag = "phase-v2519-heldout-layout-extension-four-methods-vertical-offset-corridor-reference"
    bind(ref_tag,[PATH/(name+".json") for name in ("RESULT","TRACE_AUDIT","REPLAY")],
         (PATH/"vehicle",("BODY_COMMANDS.json","NATIVE_TRACE.npz","INITIAL_STATE.npz","SETUP.json")))
    for key in PHASES:
        cell = base.read(result)["conditions"][LATER.name][key]
        assert cell["methods"]["periodic_history"]["causal_candidates_verified_for_coverage"][0]==0
        assert cell["suffix_stop_native"]==STOP
        label = key.replace("_","-")
        folder = LATER/key/"drive"
        bind("phase-v2560-vertical-causal-refusal-recovery-"+label,
             [folder/(name+".json") for name in ("RESULT","REPLAY","INDEPENDENT_AUDIT","CAUSAL_AUDIT")],
             (folder/"vehicle",("BODY_COMMANDS.json","NATIVE_TRACE.npz","INITIAL_STATE.npz","SENSORS.json.gz","SETUP.json")))
        bind("phase-v2549-vertical-full-stop-reference-"+label+"-full-stop",(PRIOR/key/"TASK.json",))
        print(f"{key}: immediate qualified geometry used at measured root {cell['actual_stopped_native']}",flush=True)
    assert all(p.is_file() for p in sources)
    once = OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    remote = OUT/"SOURCE_READBACK.json"
    sources.append(once)
    freeze(base,record,sources,"Freeze complete braking knots and bounded commitments on two modeled suffixes",remote,raw)
    gate,saved = ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        log = helper.invoke(base,"both-phases","screen",600)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner = OUT/"OWNED_CHILD"
    receipt = helper.publish(base,"readout",OUT,[*sources,remote,log,*([owner] if owner.is_file() else [])])
    binder.bound_git(base,OUT/"drive/RESULT.json",receipt)


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
