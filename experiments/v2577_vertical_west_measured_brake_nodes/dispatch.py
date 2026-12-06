"""Freeze eight measured west transfer roots and archive their brake checks."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2577-vertical-west-measured-brake-nodes"
WIDER = RUNS / "v2576_vertical_west_wider_commitment"
PARTITION = RUNS / "v2574_vertical_west_refuge_control_qualification"
STATIC = RUNS / "v2519_heldout_layout_extension_four_methods"
BOUND, TICKS = 6915, tuple(range(2700, 3401, 100))

# Imports of the frozen V2567 certificate and its dependencies.
PRIOR = RUNS / "v2549_vertical_full_stop_reference"
REFERENCE = RUNS / "v2551_vertical_common_full_stop_departure"
LATER = RUNS / "v2560_vertical_causal_refusal_recovery"
LATEST = RUNS / "v2573_vertical_west_refuge_departure_geometry"
CONTRAST = RUNS / "v2558_vertical_restart_refusal_contrast"
SCREEN = RUNS / "v2570_vertical_upstream_refuge_readback"
OBSERVATION = REFERENCE
ORACLE = RUNS / "v2546_vertical_phase_departure_windows/drive/RESULT.json"
PATH = STATIC / "vertical_offset_corridor/REFERENCE/drive"
CHECKPOINTS = ()
KEY = "horizontal_west_limit"
PHASES = ("horizontal_east_limit", KEY)
FLOOR, STOP, WAIT_SECONDS = .24353421020226934, 2200, 97


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 540
    while not (WIDER / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline, "V2576 is still open at the launch deadline"
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2576-vertical-west-wider-commitment.service"]).returncode == 0
        time.sleep(10)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PARTITION, WIDER):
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
    sources.extend(EXP / name for name in (
        "v2567_vertical_east_committed_suffix/run.py", "v2565_vertical_suffix_control_qualification/run.py",
        "v2326_global_static_bound_allocator/run_fixed.py", "v2352_online_entry_trace_validation/screen.py",
        "v2390_dense_causal_prospective/run.py", "v2385_shifted_certificates_attribution/screen.py",
    ))
    raw = {}

    def bind(tag, papers, records):
        receipt = helper.receipt(tag)
        sources.append(receipt)
        for path in papers:
            binder.bound_git(base, path, receipt)
            sources.append(path)
        hashes = indexer.indexed_members(base, receipt, token)
        for path in records:
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == hashes[relative], relative
            raw[relative] = hashes[relative]

    plan = PARTITION / "drive"
    bind("phase-v2574-vertical-west-refuge-control-qualification-readout", (plan / "RESULT.json",),
         tuple(plan / f"{BOUND}_modeled_reference_{name}" for name in ("MODELED_PLAN.npz", "BRAKE_NODES.json")))
    drive = WIDER / "long/drive"
    names = ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json")
    bind("phase-v2576-vertical-west-wider-commitment-long-physical",
         tuple(drive / name for name in (*names, "SEGMENTS.jsonl")), tuple(drive / "vehicle" / name for name in (
             "SETUP.json", "BODY_COMMANDS.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "SENSORS.json.gz")))
    assert all(base.read(drive / name)["passed"] for name in names)
    result = base.read(drive / "RESULT.json")
    assert result["status"] == "NEW_BRAKE_REFUSED" and result["additional_moving_native"] == TICKS[-1]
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
    freeze(base, record, sources, "Freeze real west intermediate states across the final braking gap", remote, raw)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, "west-measured", "screen", 420)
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
