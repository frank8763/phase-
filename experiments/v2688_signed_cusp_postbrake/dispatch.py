"""Freeze the measured post-brake root for the two native proposal variants."""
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
PRIOR = RUNS / "v2686_signed_cusp_termination_diagnosis"
PAPER = RUNS / "v2687_two_static_layouts_paper"
PARENT = RUNS / "v2685_east_static_four_methods"
DRIVE = PARENT / "rp-ccr/drive"
NATIVE = RUNS / "v2653_staggered_rpccr_production_search/solvers/RPCCR_COMMON_ALLOCATOR_SEARCH"
WAVE = "phase-v2688-signed-cusp-postbrake"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (PAPER / "QUEUE_EXIT").is_file():
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2687-two-static-layouts-paper"])
        if active.returncode and not (PAPER / "QUEUE_EXIT").is_file():
            raise RuntimeError("The static paper readout has no owned terminal state")
        time.sleep(2)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    receipt = helper.receipt("phase-v2686-signed-cusp-termination-diagnosis-readout")
    original = PRIOR / "drive/RESULT.json"
    variant = PRIOR / "drive/reverse_cusp_pose.cpp"
    proof = PRIOR / "SOURCE_READBACK.json"
    for path in (proof, original, variant):
        binder.bound_git(base, path, receipt)
    measured = base.read(original)
    assert measured["original_reproduced"] and measured["native_tick"] == 3240
    assert all(row["profile"]["actions"][0] == [10, 2200, 2200] for row in measured["variants"].values())
    inherited = base.read(proof)["files"]
    binary = str((PRIOR / "drive/reverse_cusp_pose.so").relative_to(ROOT))
    indexed = indexer.indexed_members(base, receipt, token)
    digest = measured["variants"]["reverse_cusp_pose"]["binary_sha256"]
    assert indexed[binary] == digest and inherited.setdefault(binary, digest) == digest
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [proof, original, variant, receipt, once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Freeze two proposal rules at the measured full-brake endpoint", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "postbrake", "saved", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    output = OUT / "drive/RESULT.json"
    publication = helper.publish(base, "readout", OUT, [*sources, remote, console, OUT / "OWNED_CHILD"])
    binder.bound_git(base, output if output.is_file() else OUT / "drive/FAILURE.json", publication)
    assert base.read(output)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
