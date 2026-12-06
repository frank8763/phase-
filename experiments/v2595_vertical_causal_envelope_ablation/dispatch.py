"""Bind both actual long-arm handoffs and independently archive the ablation."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2595-vertical-causal-envelope-ablation"
EAST = RUNS / "v2593_vertical_reserved_east_commitment_pair"
WEST = RUNS / "v2585_vertical_reserved_west_actual_terminal_extension"
EAST_CONTROL = RUNS / "v2592_vertical_reserved_east_later_control_qualification"
WEST_CONTROL = RUNS / "v2581_vertical_reserved_west_control_qualification"
EPISODES = {"east": (EAST / "long/drive", 11715, EAST_CONTROL / "drive"),
            "west": (WEST / "long/drive", 6915, WEST_CONTROL / "drive")}

# Constants imported by the frozen V2567 and V2565 predictor helpers.
STATIC = RUNS / "v2519_heldout_layout_extension_four_methods"
PARTITION = EAST_CONTROL
PRIOR = RUNS / "v2549_vertical_full_stop_reference"
REFERENCE = RUNS / "v2551_vertical_common_full_stop_departure"
LATER = RUNS / "v2560_vertical_causal_refusal_recovery"
LATEST = RUNS / "v2590_vertical_reserved_east_departure_windows"
CONTRAST = RUNS / "v2558_vertical_restart_refusal_contrast"
SCREEN = RUNS / "v2570_vertical_upstream_refuge_readback"
OBSERVATION = REFERENCE
ORACLE = RUNS / "v2546_vertical_phase_departure_windows/drive/RESULT.json"
PATH = STATIC / "vertical_offset_corridor/REFERENCE/drive"
CHECKPOINTS = ()
KEY, PHASES = "horizontal_east_limit", ("horizontal_east_limit", "horizontal_west_limit")
FLOOR, STOP, WAIT_SECONDS = .24353421020226934, 2200, 97


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (EAST, WEST, EAST_CONTROL, WEST_CONTROL):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    sources.append(OUT / "VERIFIED_RECONSTRUCTION_CLEANUP.json")
    sources.extend(EXP / name for name in (
        "v2567_vertical_east_committed_suffix/run.py", "v2565_vertical_suffix_control_qualification/run.py",
        "v2326_global_static_bound_allocator/run_fixed.py", "v2352_online_entry_trace_validation/screen.py",
        "v2390_dense_causal_prospective/run.py", "v2385_shifted_certificates_attribution/screen.py",
        "v2361_crossing_periodic_constraint_tube/tube.py",
    ))
    raw = {}

    def bind(tag, metadata, data):
        receipt = helper.receipt(tag)
        sources.append(receipt)
        for path in metadata:
            binder.bound_git(base, path, receipt)
            sources.append(path)
        hashes = indexer.indexed_members(base, receipt, token)
        for path in data:
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == hashes[relative], relative
            raw[relative] = hashes[relative]

    long_tags = {"east": "phase-v2593-vertical-reserved-east-commitment-pair-long-physical",
                 "west": "phase-v2585-vertical-reserved-west-actual-terminal-extension-long-physical"}
    control_tags = {"east": "phase-v2592-vertical-reserved-east-later-control-qualification-readout",
                    "west": "phase-v2581-vertical-reserved-west-control-qualification-readout"}
    for phase, (drive, departure, control) in EPISODES.items():
        proofs = tuple(drive / (name + ".json") for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT"))
        bind(long_tags[phase], (*proofs, drive / "SEGMENTS.jsonl"), tuple(drive / "vehicle" / name for name in (
            "SETUP.json", "BODY_COMMANDS.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "SENSORS.json.gz")))
        assert all(base.read(path)["passed"] for path in proofs)
        assert base.read(drive / "RESULT.json")["classification"] == "strict_arrival"
        plan = control / f"{departure}_modeled_reference_MODELED_PLAN.npz"
        bind(control_tags[phase], (control / "RESULT.json",), (plan,))
        registered = next(row for row in base.read(control / "RESULT.json")["roots"]
                          if row["actual_stopped_native"] == departure)
        assert binder.digest(record, plan) == registered["modes"]["modeled_reference"]["plan_sha256"]
    build = STATIC / "BUILD.json"
    binary = ROOT / base.read(build)["binary_path"]
    assert binder.digest(record, binary) == base.read(build)["binary_sha256"]
    sources.extend((build, binary))
    assert all(path.is_file() for path in sources)
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze the true east and west handoffs for the causal-envelope ablation", remote, raw)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, "envelope-ablation", "screen", 420)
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
