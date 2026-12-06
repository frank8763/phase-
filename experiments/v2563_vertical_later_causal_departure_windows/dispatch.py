"""Freeze measured observations and one audited full reference path."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP,RUNS = ROOT/"experiments",ROOT/"runs"
OUT = RUNS/HERE.name
WAVE = "phase-v2563-vertical-later-causal-departure-windows"
OBSERVATION = RUNS/"v2562_vertical_extended_stationary_observation"
PATH = RUNS/"v2519_heldout_layout_extension_four_methods/vertical_offset_corridor/REFERENCE/drive"
ORACLE = RUNS/"v2546_vertical_phase_departure_windows/drive/RESULT.json"
LATEST = RUNS/"v2561_vertical_causal_departure_windows"
PHASES = ("horizontal_east_limit","horizontal_west_limit")
CHECKPOINTS = (4400,6600)
WAIT_SECONDS = 97
STOP = 2200
FLOOR = .24353421020226934


def load(path,name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(preflight=False):
    assert os.sched_getaffinity(0)=={5}
    os.chdir(ROOT)
    verify_closed = load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for parent in (OBSERVATION,ORACLE.parents[1],LATEST):
        assert (parent/"QUEUE.once").is_file()
        verify_closed(parent)
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    helper.OUT,helper.HERE,helper.WAVE = OUT,HERE,WAVE
    binder = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    token = record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    sources = [*(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py")),
               *(EXP/name for name in (
                   "v2547_vertical_dynamic_native_zero/horizontal_axis.py",
                   "v2390_dense_causal_prospective/run.py",
                   "v2361_crossing_periodic_constraint_tube/tube.py",
                   "v2305_crossing_brake/screen.py",
                   "v2385_shifted_certificates_attribution/screen.py",
                   "v2320_range_quantized_crossing/screen.py",
                   "v2561_vertical_causal_departure_windows/run.py",
               ))]
    raw = {}

    def bind(folder,tag,metadata,vehicle):
        receipt = helper.receipt(tag)
        sources.append(receipt)
        for name in metadata:
            source = folder/name
            binder.bound_git(base,source,receipt)
            sources.append(source)
        if vehicle:
            members = indexer.indexed_members(base,receipt,token)
            for name in vehicle:
                source = folder/"vehicle"/name
                key = str(source.relative_to(ROOT))
                assert binder.digest(record,source)==members[key],key
                raw[key] = members[key]
        return base.read(folder/"RESULT.json")

    oracle_tag = "phase-v2546-vertical-phase-departure-windows-readout"
    old = bind(ORACLE.parent,oracle_tag,("RESULT.json",),())
    assert old["period_end_integer_s"]==WAIT_SECONDS and old["forecast_floor_m"]==FLOOR
    tag = "phase-v2519-heldout-layout-extension-four-methods-vertical-offset-corridor-reference"
    ref = bind(PATH,tag,
               ("RESULT.json","TRACE_AUDIT.json","REPLAY.json","INDEPENDENT_AUDIT.json"),
               ("SETUP.json","NATIVE_TRACE.npz","INITIAL_STATE.npz"))
    assert ref["development_pose_arrival"] and ref["normal_native"]==9595 and ref["stop_native"]==STOP
    certificate = bind(PATH.parents[1]/"CERTIFICATE/drive",tag.replace("-reference","-certificate"),
                       ("RESULT.json",),())
    assert certificate["nominal_refusal_count"]==0 and certificate["terminal_stop"]["accepted"]
    previous = bind(LATEST/"drive","phase-v2561-vertical-causal-departure-windows-readout",("RESULT.json",),())
    assert previous["passed"] and tuple(previous["conditions"])==PHASES
    physical = bind(OBSERVATION/"SUMMARY/drive","phase-v2562-vertical-extended-stationary-observation-summary",
                    ("RESULT.json",),())
    assert any((cell.get("physical_steps") or 0)>=CHECKPOINTS[0] and
               cell["classification"] in ("stationary_observation_complete","safety_refusal")
               for cell in physical["conditions"].values())
    for key in PHASES:
        cell = physical["conditions"][key]
        if cell["classification"] not in ("stationary_observation_complete","safety_refusal"):
            continue
        folder = OBSERVATION/key/"drive"
        tag = "phase-v2562-vertical-extended-stationary-observation-"+key.replace("_","-")
        observed = bind(folder,tag,
                        ("RESULT.json","TRAJECTORY_AUDIT.json","OBSERVATION_AUDIT.json","REPLAY.json","INDEPENDENT_AUDIT.json"),
                        ("SETUP.json","SENSORS.json.gz","NATIVE_TRACE.npz","INITIAL_STATE.npz"))
        assert observed["passed"] and observed["stop_native"]==STOP
        assert base.read(folder/"TRAJECTORY_AUDIT.json")["verified_sensor_packets"]==observed["physical_steps"]//5+1
        print(f"{key}: measured {observed['physical_steps']} stationary steps bound to actual remote evidence",flush=True)
    assert all(path.is_file() for path in sources)
    if preflight:
        return

    once = OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)
    remote = OUT/"SOURCE_READBACK.json"
    freeze(base,record,sources,"Freeze later causal departure geometry from both longer physical observations",remote,raw)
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
    if sys.argv[1:]==["--preflight"]:
        main(preflight=True)
        sys.exit(0)
    assert not sys.argv[1:]
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
