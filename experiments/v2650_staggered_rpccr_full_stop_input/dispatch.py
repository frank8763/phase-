"""Bind original guided and projected profiles to the full-stop search."""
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
PRIOR = RUNS / "v2648_staggered_rpccr_projected_brake_profile"
GUIDED = RUNS / "v2646_staggered_native_search_diagnosis"
PAIR = RUNS / "v2645_staggered_matched_reverse_physical"
REFERENCE = RUNS / "v2639_staggered_signed_terminal_physical/drive"
WAVE = "phase-v2650-staggered-rpccr-full-stop-input"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    failed = RUNS / "v2649_staggered_rpccr_full_stop_search"
    while not (failed / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2649-staggered-rpccr-full-stop-search.service"]).returncode:
            raise RuntimeError("The original full-stop search ended without a terminal record")
        time.sleep(3)
    assert (failed / "QUEUE_EXIT").read_text().strip() == "1"
    assert (HERE / "search.py").read_bytes() == (EXP / failed.name / "search.py").read_bytes()
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PRIOR, PAIR):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api

    native = helper.receipt("phase-v2648-staggered-rpccr-projected-brake-profile-readout")
    guided = helper.receipt("phase-v2646-staggered-native-search-diagnosis-readout")
    manifest = PRIOR / "SOURCE_READBACK.json"
    prior = PRIOR / "drive/RESULT.json"
    source = GUIDED / "solvers/reverse_entry/RPCCR_ROUTE_PRIORITY.cpp"
    binder.bound_git(base, source, guided)
    for path in (manifest, prior):
        binder.bound_git(base, path, native)
    entry = base.read(prior)
    assert not entry["predicted_arrival_and_full_brakes"]
    assert entry["segments"][0]["proof"]["admitted"] and not entry["segments"][-1]["proof"]["admitted"]
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "search.py")]
    sources.extend((native, manifest, prior, guided, source))
    failed_receipt = helper.receipt("phase-v2649-staggered-rpccr-full-stop-search-readout")
    failed_console = failed / "saved-screen.console"
    binder.bound_git(base, failed_console, failed_receipt)
    assert "argument 1: TypeError: argument must be an ndarray" in failed_console.read_text()
    sources.extend((failed_receipt, failed_console))
    inherited = base.read(manifest)["files"]
    for path, sha in inherited.items():
        assert binder.digest(record, ROOT / path) == sha, path

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze RP-CCR search with full braking transitions and strict endpoint yaw", remote, inherited)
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
    built = OUT / "solvers/RPCCR_FULL_BRAKE_SEARCH.cpp"
    if built.is_file():
        sources.append(built)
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
