"""Bind the archived measured controls to one native diagnostic wave."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2644_staggered_signed_native_entry"
PAIR = RUNS / "v2645_staggered_matched_reverse_physical"
REFERENCE = RUNS / "v2639_staggered_signed_terminal_physical/drive"
WAVE = "phase-v2646-staggered-native-search-diagnosis"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PRIOR, PAIR):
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

    native = helper.receipt("phase-v2644-staggered-signed-native-entry-readout")
    manifest = PRIOR / "SOURCE_READBACK.json"
    prior = PRIOR / "drive/RESULT.json"
    for path in (manifest, prior):
        binder.bound_git(base, path, native)
    anchor = base.read(prior)
    assert all(row["command"] == [0., 0.] for root in anchor["roots"].values() for row in root["returns"]["MPPI"])
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "search.py")]
    sources.extend((native, manifest, prior))
    for method in ("rpp", "dwa-signed"):
        receipt = helper.receipt(f"phase-v2645-staggered-matched-reverse-physical-{method}-physical")
        audit = PAIR / method / "drive/MATCHED_REVERSE_AUDIT.json"
        binder.bound_git(base, audit, receipt)
        assert base.read(audit)["measured_reverse_progress"]
        sources.extend((receipt, audit))

    inherited = base.read(manifest)["files"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    indexed = indexer.indexed_members(base, native, token)
    for name in ("RPCCR_LIVE_PROFILE_REJECTION.json", "RPCCR_LIVE_INPUTS.json"):
        path = str((PRIOR / "solvers/reverse_entry/profile" / name).relative_to(ROOT))
        inherited[path] = indexed[path]
    for path, sha in inherited.items():
        assert binder.digest(record, ROOT / path) == sha, path

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze signed MPPI route extent and RP-CCR public-route search priority", remote, inherited)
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
    built = OUT / "solvers/reverse_entry/RPCCR_ROUTE_PRIORITY.cpp"
    if built.is_file():
        sources.append(built)
    archived = helper.publish(base, "readout", OUT, [*sources, remote, console, OUT / "OWNED_CHILD"])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, archived)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
