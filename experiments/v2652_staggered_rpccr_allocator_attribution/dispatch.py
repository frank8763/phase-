"""Freeze three allocator traces for the exact returned profile."""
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
PRIOR = RUNS / "v2650_staggered_rpccr_full_stop_input"
MPPI = RUNS / "v2651_staggered_mppi_live_reverse"
PAIR = RUNS / "v2645_staggered_matched_reverse_physical"
REFERENCE = RUNS / "v2639_staggered_signed_terminal_physical/drive"
WAVE = "phase-v2652-staggered-rpccr-allocator-attribution"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    while not (MPPI / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2651-staggered-mppi-live-reverse.service"]).returncode:
            raise RuntimeError("The MPPI physical branch has no owned terminal record")
        time.sleep(3)
    for scope in (PRIOR, PAIR, MPPI):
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

    native = helper.receipt("phase-v2650-staggered-rpccr-full-stop-input-readout")
    manifest = PRIOR / "SOURCE_READBACK.json"
    prior = PRIOR / "drive/RESULT.json"
    for path in (manifest, prior):
        binder.bound_git(base, path, native)
    result = base.read(prior)
    assert result["native_return_code"] == 0 and not result["predicted_arrival_and_full_brakes"]

    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    sources.extend((native, manifest, prior))
    mppi_receipt = helper.receipt("phase-v2651-staggered-mppi-live-reverse-mppi-physical")
    mppi_result = MPPI / "mppi/drive/RESULT.json"
    binder.bound_git(base, mppi_result, mppi_receipt)
    sources.extend((mppi_receipt, mppi_result))
    inherited = base.read(manifest)["files"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    indexed = indexer.indexed_members(base, native, token)
    binary = str((PRIOR / "solvers/RPCCR_FULL_BRAKE_SEARCH.so").relative_to(ROOT))
    inherited[binary] = indexed[binary]
    assert inherited[binary] == result["build"]["RPCCR_FULL_BRAKE_SEARCH.so"]
    for path, sha in inherited.items():
        assert binder.digest(record, ROOT / path) == sha, path

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze native versus common allocator differential on the exact signed action sequence", remote, inherited)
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
