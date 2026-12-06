"""Freeze the signed reference and one verified correction, then run once."""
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
PREVIOUS = RUNS / "v2657_staggered_rpccr_terminal_screen"
REFERENCE = RUNS / "v2656_staggered_rpccr_physical_continuation/rpccr/drive"
WAVE = "phase-v2658-staggered-rpccr-terminal-physical"
STOP, CORRECTION = 2200, 160


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (PREVIOUS / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2657-staggered-rpccr-terminal-screen.service"]).returncode:
            raise RuntimeError("V2657 stopped before its owned terminal state")
        time.sleep(3)
    assert (PREVIOUS / "QUEUE.once").is_file()
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PREVIOUS)

    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    receipt = helper.receipt("phase-v2657-staggered-rpccr-terminal-screen-readout")
    prior = helper.receipt("phase-v2656-staggered-rpccr-physical-continuation-rpccr-physical")
    manifest = PREVIOUS / "SOURCE_READBACK.json"
    result = PREVIOUS / "drive/RESULT.json"
    requests = PREVIOUS / "drive/CORRECTION_REQUESTS.json"
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources.extend((receipt, prior, manifest, result, requests))
    for path in (manifest, result, requests):
        binder.bound_git(base, path, receipt)
    correction = base.read(result)["selected"]
    assert correction and correction["qualified"] and correction["duration_native"] == CORRECTION
    assert correction["gear"] == -1 and correction["proof"]["admitted"]
    indexed = indexer.indexed_members(base, receipt, token)
    assert indexed[str(requests.relative_to(ROOT))] == binder.digest(record, requests)
    inherited = base.read(manifest)["files"]
    binder.bound_git(base, REFERENCE / "SIGNED_BLOCKS.jsonl", prior)
    assert inherited[str((REFERENCE / "SIGNED_BLOCKS.jsonl").relative_to(ROOT))] == binder.digest(record, REFERENCE / "SIGNED_BLOCKS.jsonl")
    for path, sha in inherited.items():
        assert binder.digest(record, ROOT / path) == sha, path

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze staggered physical reference and the certified stopped-root correction", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "rpccr", "capture", 2400)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    scope = OUT / "rpccr"
    extras = [scope / "drive" / name for name in ("SIGNED_BLOCKS.jsonl", "RECONSTRUCTED_SIGNED_BLOCKS.jsonl",
              "CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json", "SOURCE_MANIFEST.json") if (scope / "drive" / name).is_file()]
    archive = helper.publish(base, "rpccr-physical", scope, [*sources, remote, console, OUT / "OWNED_CHILD", *extras])
    for path in extras:
        binder.bound_git(base, path, archive)
    for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"):
        proof = scope / "drive" / (name + ".json")
        binder.bound_git(base, proof, archive)
        assert base.read(proof)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
