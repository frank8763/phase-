"""Bind the common allocator fixture and verified native search base."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2652_staggered_rpccr_allocator_attribution"
GUIDED = RUNS / "v2650_staggered_rpccr_full_stop_input"
PAIR = RUNS / "v2645_staggered_matched_reverse_physical"
REFERENCE = RUNS / "v2639_staggered_signed_terminal_physical/drive"
WAVE = "phase-v2653-staggered-rpccr-production-search"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PRIOR, PAIR, GUIDED):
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

    diagnostic = helper.receipt("phase-v2652-staggered-rpccr-allocator-attribution-readout")
    native = helper.receipt("phase-v2650-staggered-rpccr-full-stop-input-readout")
    manifest = PRIOR / "SOURCE_READBACK.json"
    prior = PRIOR / "drive/RESULT.json"
    original = GUIDED / "drive/RESULT.json"
    source = GUIDED / "solvers/RPCCR_FULL_BRAKE_SEARCH.cpp"
    for path, proof in ((manifest, diagnostic), (prior, diagnostic), (original, native), (source, native)):
        binder.bound_git(base, path, proof)
    assert base.read(prior)["divergence_vs_cpp"]["python_common"]["controls"]["first_native_offset"] == 1
    assert not base.read(original)["predicted_arrival_and_full_brakes"]
    production = EXP / "v2326_global_static_bound_allocator/production_prediction.cpp"
    accelerator = EXP / "v1046_retreat_entry_timed_route/fast_predict.cpp"
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "search.py")]
    sources.extend((diagnostic, manifest, prior, native, original, source, production, accelerator))

    inherited = base.read(manifest)["files"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    indexed = indexer.indexed_members(base, diagnostic, token)
    name = str((PRIOR / "drive/ALLOCATOR_TRACES.npz").relative_to(ROOT))
    inherited[name] = indexed[name]
    assert inherited[name] == base.read(prior)["evidence_sha256"]
    for path, sha in inherited.items():
        assert binder.digest(record, ROOT / path) == sha, path

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze production-equivalent native edge expansion and full-stop RP-CCR search", remote, inherited)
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
    for name in ("RPCCR_COMMON_ALLOCATOR_SEARCH.cpp", "PRODUCTION_EQUIVALENCE.json"):
        proof = OUT / "solvers" / name
        if proof.is_file():
            sources.append(proof)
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
