"""Bind the measured east refuge and publish departure windows for the reserved route."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PREVIOUS = RUNS / "v2587_vertical_east_actual_upstream_refuge"
CONTROL = RUNS / "v2589_vertical_reserved_east_control_qualification"
STATIC = RUNS / "v2579_vertical_local_reserve_static_reference"
WAVE = "phase-v2590-vertical-reserved-east-departure-windows"
KEY = "horizontal_east_limit"
STOP_ROOTS = (6515, 8715, 10915)

# Constants imported by the frozen V2564 and V2561 geometry routines.
LATER = RUNS / "v2560_vertical_causal_refusal_recovery"
OBSERVATION = RUNS / "v2551_vertical_common_full_stop_departure"
ORACLE = RUNS / "v2546_vertical_phase_departure_windows/drive/RESULT.json"
PATH = STATIC / "vertical_offset_corridor/REFERENCE/drive"
CHECKPOINTS = ()
PHASES = (KEY,"horizontal_west_limit")
FLOOR, STOP, WAIT_SECONDS = .24353421020226934, 2200, 97


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PREVIOUS, CONTROL, STATIC):
        assert (scope / "QUEUE.once").is_file()
        verify(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    sources.extend(EXP / name for name in (
        "v2564_vertical_stopped_suffix_windows/run.py", "v2561_vertical_causal_departure_windows/run.py",
        "v2547_vertical_dynamic_native_zero/horizontal_axis.py", "v2390_dense_causal_prospective/run.py",
        "v2361_crossing_periodic_constraint_tube/tube.py", "v2385_shifted_certificates_attribution/screen.py",
    ))
    sources.append(ROOT / "docs/PHASE_VERTICAL_MATCHED_COMMITMENT_20261206.md")
    sources.append(OUT / "VERIFIED_RECONSTRUCTION_CLEANUP.json")
    raw = {}

    def bind(scope, tag, metadata, vehicle):
        receipt = helper.receipt(tag)
        sources.append(receipt)
        for name in metadata:
            path = scope / name
            binder.bound_git(base, path, receipt)
            sources.append(path)
        members = indexer.indexed_members(base, receipt, token)
        for name in vehicle:
            path = scope / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == members[relative], relative
            raw[relative] = members[relative]

    failed = CONTROL / "drive/RESULT.json"
    control_receipt = helper.receipt("phase-v2589-vertical-reserved-east-control-qualification-readout")
    binder.bound_git(base, failed, control_receipt)
    sources.extend((failed, control_receipt))
    earlier = base.read(failed)
    assert earlier["passed"] and sum(len(row["modes"]) for row in earlier["roots"]) == 6
    assert not any(mode["eligible_for_real_followup"] for row in earlier["roots"] for mode in row["modes"].values())
    drive = PREVIOUS / KEY / "drive"
    metadata = ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json")
    bind(drive, "phase-v2587-vertical-east-actual-upstream-refuge-east-refuge", metadata,
         ("SETUP.json", "NATIVE_TRACE.npz", "SENSORS.json.gz"))
    assert all(base.read(drive / name)["passed"] for name in metadata)
    assert base.read(drive / "RESULT.json")["actual_native"] in STOP_ROOTS
    bind(PATH, "phase-v2579-vertical-local-reserve-static-reference-reference",
         ("RESULT.json",), ("SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz"))
    assert base.read(PATH / "RESULT.json")["development_pose_arrival"]
    assert all(path.is_file() for path in sources)
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze fixed east departure windows on the shared reserved route", remote, raw)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, "east-refuge", "screen", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner = OUT / "OWNED_CHILD"
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, *([owner] if owner.is_file() else [])])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, receipt)
    assert base.read(result)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
