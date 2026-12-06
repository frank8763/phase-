"""Bind the archived approximate proposal binary and unchanged exact gate."""
from datetime import datetime, timezone
import importlib.util
import os
import subprocess
import time
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2650_staggered_rpccr_full_stop_input"
GUIDED = RUNS / "v2653_staggered_rpccr_production_search"
DIFFERENTIAL = RUNS / "v2654_staggered_production_expander_attribution"
PAIR = RUNS / "v2645_staggered_matched_reverse_physical"
REFERENCE = RUNS / "v2639_staggered_signed_terminal_physical/drive"
WAVE = "phase-v2655-staggered-rpccr-proposal-under-common-gate"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    while not (DIFFERENTIAL / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2654-staggered-production-expander-attribution.service"]).returncode:
            raise RuntimeError("The allocator differential terminated without a queue record")
        time.sleep(3)
    assert (GUIDED / "QUEUE_EXIT").read_text().strip() == "1"
    for scope in (PRIOR, PAIR, DIFFERENTIAL):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api

    diagnostic = helper.receipt("phase-v2654-staggered-production-expander-attribution-readout")
    proposal = helper.receipt("phase-v2653-staggered-rpccr-production-search-readout")
    native = helper.receipt("phase-v2650-staggered-rpccr-full-stop-input-readout")
    manifest = DIFFERENTIAL / "SOURCE_READBACK.json"
    review = DIFFERENTIAL / "drive/RESULT.json"
    prior = PRIOR / "drive/RESULT.json"
    rejected = GUIDED / "solvers/PRODUCTION_EQUIVALENCE.json"
    for path, proof in ((manifest, diagnostic), (review, diagnostic), (prior, native), (rejected, proposal)):
        binder.bound_git(base, path, proof)
    assert not base.read(rejected)["passed"]
    assert base.read(review)["divergence_vs_cpp"]["python_common"]["controls"]["first_native_offset"] == 87
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    sources.extend((diagnostic, manifest, review, prior, native, proposal, rejected))
    inherited = base.read(manifest)["files"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    indexed = indexer.indexed_members(base, proposal, token)
    binary = str((GUIDED / "solvers/RPCCR_COMMON_ALLOCATOR_SEARCH.so").relative_to(ROOT))
    assert inherited[binary] == indexed[binary]
    for path, sha in inherited.items():
        assert binder.digest(record, ROOT / path) == sha, path

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze approximate route-priority proposal and independent common-allocator admission", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 300)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    requests = OUT / "drive/SIGNED_REQUESTS.json"
    if requests.is_file():
        sources.append(requests)
    archived = helper.publish(base, "readout", OUT, [*sources, remote, console, OUT / "OWNED_CHILD"])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, archived)
    assert base.read(result)["completed"]
    if requests.is_file():
        binder.bound_git(base, requests, archived)



if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
