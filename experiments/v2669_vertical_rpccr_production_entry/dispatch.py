"""Freeze the measured dynamic roots and two archived analytical expanders."""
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
SCREEN = RUNS / "v2664_vertical_native_postcross_entry"
QUEUE = RUNS / "v2668_vertical_native_forward_remaining"
GEOMETRY = RUNS / "v2625_vertical_rpccr_tracking_transfer_geometry"
PARENT = RUNS / "v2599_vertical_native_matched_commitment"
STATIC = RUNS / "v2655_staggered_rpccr_proposal_under_common_gate"
LEGACY = RUNS / "v2281_strong_common_comparison/analysis_cache/analytical_cache/d6ab539759e8f5145cd3.so"
PROPOSER = RUNS / "v2653_staggered_rpccr_production_search/solvers/RPCCR_COMMON_ALLOCATOR_SEARCH.so"
ROOTS = {"east": 17315, "west": 12515}
WAVE = "phase-v2669-vertical-rpccr-production-entry"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (QUEUE / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2668-vertical-native-forward-remaining.service"]).returncode:
            raise RuntimeError("The baseline queue has no active owner or terminal result")
        time.sleep(5)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for folder in (QUEUE, SCREEN, STATIC):
        assert (folder / "QUEUE.once").is_file()
        closed(folder)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    screen_receipt = helper.receipt("phase-v2664-vertical-native-postcross-entry-readout")
    static_receipt = helper.receipt("phase-v2655-staggered-rpccr-proposal-under-common-gate-readout")
    queue_receipt = helper.receipt("phase-v2668-vertical-native-forward-remaining-summary")
    source = SCREEN / "SOURCE_READBACK.json"
    static_source = STATIC / "SOURCE_READBACK.json"
    result = SCREEN / "drive/RESULT.json"
    static_result = STATIC / "drive/RESULT.json"
    summary = QUEUE / "SUMMARY/drive/RESULT.json"
    for path, receipt in ((source, screen_receipt), (result, screen_receipt),
                          (static_source, static_receipt), (static_result, static_receipt), (summary, queue_receipt)):
        binder.bound_git(base, path, receipt)
    inherited = base.read(source)["files"]
    archived_compiler = base.read(static_source)["files"]
    key = str(PROPOSER.relative_to(ROOT))
    inherited[key] = archived_compiler[key]
    assert base.read(static_result)["build"]["archived_proposal_binary_sha256"] == inherited[key]
    original = indexer.indexed_members(base, screen_receipt, token)
    for phase in ROOTS:
        for name in ("profile/RPCCR_LIVE_INPUTS.json", "profile/RPCCR_LIVE_PROFILE_REJECTION.json", "inputs/SETUP.json"):
            key = str((SCREEN / "solvers" / phase / name).relative_to(ROOT))
            inherited[key] = original[key]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [*(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")), once,
               source, result, screen_receipt, static_source, static_result, static_receipt, summary, queue_receipt]
    freeze(base, record, sources, "Register production-allocator RP-CCR proposals from both measured dynamic stops", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    requests = sorted((OUT / "drive").glob("*-REQUESTS.json"))
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, OUT / "OWNED_CHILD", *requests])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, receipt)
    assert base.read(result)["completed"]
    for path in requests:
        binder.bound_git(base, path, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
