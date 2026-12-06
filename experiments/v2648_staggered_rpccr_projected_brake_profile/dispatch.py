"""Bind the guided planner result to the full-brake qualification."""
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
PRIOR = RUNS / "v2646_staggered_native_search_diagnosis"
PAIR = RUNS / "v2645_staggered_matched_reverse_physical"
REFERENCE = RUNS / "v2639_staggered_signed_terminal_physical/drive"
WAVE = "phase-v2648-staggered-rpccr-projected-brake-profile"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    failed = RUNS / "v2647_staggered_rpccr_full_brake_profile"
    while not (failed / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2647-staggered-rpccr-full-brake-profile.service"]).returncode:
            raise RuntimeError("Original full-brake preflight ended without an owned terminal state")
        time.sleep(3)
    assert (failed / "QUEUE_EXIT").read_text().strip() == "1"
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

    native = helper.receipt("phase-v2646-staggered-native-search-diagnosis-readout")
    manifest = PRIOR / "SOURCE_READBACK.json"
    prior = PRIOR / "drive/RESULT.json"
    for path in (manifest, prior):
        binder.bound_git(base, path, native)
    entry = base.read(prior)["roots"]["reverse_entry"]["RP-CCR"]
    assert entry["priority"]["passed"] and entry["first_action"]["complete_brake"]["admitted"]
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    sources.extend((native, manifest, prior))
    failure = helper.receipt("phase-v2647-staggered-rpccr-full-brake-profile-readout")
    console = failed / "saved-screen.console"
    binder.bound_git(base, console, failure)
    assert "abs(turn) <= abs(speed) / 1.32" in console.read_text()
    sources.extend((failure, console))

    inherited = base.read(manifest)["files"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    indexed = indexer.indexed_members(base, native, token)
    name = str((PRIOR / "solvers/reverse_entry/RPCCR_RECONSTRUCTED_PROFILE.npz").relative_to(ROOT))
    inherited[name] = indexed[name]
    assert inherited[name] == entry["frozen_build"]["reconstructed_profile_sha256"]
    for path, sha in inherited.items():
        assert binder.digest(record, ROOT / path) == sha, path

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze curvature-projected native RP-CCR and the complete common brake", remote, inherited)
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
