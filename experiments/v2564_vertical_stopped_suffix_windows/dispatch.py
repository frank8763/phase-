"""Freeze four measured roots and the previously audited static reference."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP,RUNS = ROOT/"experiments",ROOT/"runs"
OUT = RUNS/HERE.name
WAVE = "phase-v2564-vertical-stopped-suffix-windows"
OBSERVATION = RUNS/"v2551_vertical_common_full_stop_departure"
LATER = RUNS/"v2560_vertical_causal_refusal_recovery"
LATEST = RUNS/"v2563_vertical_later_causal_departure_windows"
PATH = RUNS/"v2519_heldout_layout_extension_four_methods/vertical_offset_corridor/REFERENCE/drive"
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
    for scope in (OBSERVATION,LATER,LATEST):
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
    sources = [*(HERE/n for n in ("PROTOCOL.md","dispatch.py","run.py")),
               *(EXP/n for n in (
                   "v2561_vertical_causal_departure_windows/run.py",
                   "v2547_vertical_dynamic_native_zero/horizontal_axis.py",
                   "v2390_dense_causal_prospective/run.py",
                   "v2361_crossing_periodic_constraint_tube/tube.py",
                   "v2385_shifted_certificates_attribution/screen.py",
                   "v2320_range_quantized_crossing/screen.py",
               ))]
    raw = {}

    def bind(folder,tag,metadata,vehicle=()):
        receipt = helper.receipt(tag)
        sources.append(receipt)
        for name in metadata:
            file = folder/(name+".json")
            binder.bound_git(base,file,receipt)
            sources.append(file)
        if vehicle:
            members = indexer.indexed_members(base,receipt,token)
            for name in vehicle:
                file = folder/"vehicle"/name
                path = str(file.relative_to(ROOT))
                assert binder.digest(record,file)==members[path],path
                raw[path] = members[path]
        return base.read(folder/"RESULT.json")

    latest = bind(LATEST/"drive","phase-v2563-vertical-later-causal-departure-windows-readout",("RESULT",))
    assert latest["passed"]
    assert all(not arm.get("causal_candidates_verified_for_coverage")
               for roots in latest["conditions"].values() for root in roots for arm in root["methods"].values())
    ref_tag = "phase-v2519-heldout-layout-extension-four-methods-vertical-offset-corridor-reference"
    static = bind(PATH,ref_tag,("RESULT","TRACE_AUDIT","REPLAY","INDEPENDENT_AUDIT"),
                  ("SETUP.json","NATIVE_TRACE.npz","INITIAL_STATE.npz"))
    assert static["development_pose_arrival"] and static["stop_native"]==STOP
    certificate = bind(PATH.parents[1]/"CERTIFICATE/drive",ref_tag.replace("-reference","-certificate"),("RESULT",))
    assert certificate["nominal_refusal_count"]==0 and certificate["terminal_stop"]["accepted"]
    for scope,tag in ((OBSERVATION,"phase-v2551-vertical-common-full-stop-departure"),
                      (LATER,"phase-v2560-vertical-causal-refusal-recovery")):
        for key in PHASES:
            folder = scope/key/"drive"
            metadata = ("RESULT","REPLAY","INDEPENDENT_AUDIT","TRAJECTORY_AUDIT")
            if scope==LATER:
                metadata += ("CAUSAL_AUDIT",)
            value = bind(folder,tag+"-"+key.replace("_","-"),metadata,
                         ("SETUP.json","NATIVE_TRACE.npz","SENSORS.json.gz"))
            assert value["passed"] and value["stop_native"]==STOP and value["classification"]=="safety_refusal"
            assert all(base.read(folder/(name+".json"))["passed"] for name in metadata)
            print(f"{scope.name} {key}: audited native {value['physical_steps']}",flush=True)
    assert all(source.is_file() for source in sources)
    once = OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    remote = OUT/"SOURCE_READBACK.json"
    sources.append(once)
    freeze(base,record,sources,"Freeze four measured stop roots for causal reference-suffix geometry",remote,raw)
    gate,saved = ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        log = helper.invoke(base,"four-stopped-roots","screen",600)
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
