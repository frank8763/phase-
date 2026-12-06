"""Bind the archived V2685 RP-CCR refusal root before the matched diagnosis."""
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
PARENT = RUNS / "v2685_east_static_four_methods"
DRIVE = PARENT / "rp-ccr/drive"
NATIVE = RUNS / "v2653_staggered_rpccr_production_search/solvers/RPCCR_COMMON_ALLOCATOR_SEARCH"
WAVE = "phase-v2686-signed-cusp-termination-diagnosis"
ASSETS = ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (PARENT / "QUEUE_EXIT").is_file():
        running = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2685-east-static-four-methods"])
        if running.returncode and not (PARENT / "QUEUE_EXIT").is_file():
            raise RuntimeError("The four-method comparison has no owned terminal state")
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    summary = PARENT / "SUMMARY/drive/RESULT.json"
    all_arms = helper.receipt("phase-v2685-east-static-four-methods-summary")
    arm = helper.receipt("phase-v2685-east-static-four-methods-rp-ccr-physical")
    original = helper.receipt("phase-v2653-staggered-rpccr-production-search-readout")
    binder.bound_git(base, summary, all_arms)
    binder.bound_git(base, NATIVE.with_suffix(".cpp"), original)
    source = PARENT / "SOURCE_READBACK.json"
    arm_paths = [source, *(DRIVE / name for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
                 "CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json", "NATIVE_REPLIES.jsonl", "SIGNED_BLOCKS.jsonl"))]
    for path in arm_paths:
        binder.bound_git(base, path, arm)
    outcome = base.read(DRIVE / "RESULT.json")
    assert outcome["termination"] == "no_signed_progress_reply" and outcome["physical_steps"] == 5440
    inherited = base.read(source)["files"]
    index = indexer.indexed_members(base, arm, token)
    for name in ASSETS:
        relative = str((DRIVE / "vehicle" / name).relative_to(ROOT))
        assert inherited.setdefault(relative, index[relative]) == index[relative], relative
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [*arm_paths, arm, all_arms, summary, original, NATIVE.with_suffix(".cpp"), once,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Freeze the signed-cusp termination factorial on one measured state", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "cusp", "saved", 900)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    variants = sorted((OUT / "drive").glob("*.cpp"))
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, OUT / "OWNED_CHILD", *variants])
    binder.bound_git(base, result if result.is_file() else OUT / "drive/FAILURE.json", receipt)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
