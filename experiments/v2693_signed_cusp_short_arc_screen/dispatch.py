"""Freeze the audited stopped cusp for the bounded correction bank."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2692_signed_cusp_duplicate_scan_audit"
PARENT = RUNS / "v2691_signed_cusp_capture_entry"
DRIVE = PARENT / "rp-ccr/drive"
WAVE = "phase-v2693-signed-cusp-short-arc-screen"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    receipt = helper.receipt("phase-v2692-signed-cusp-duplicate-scan-audit-readout")
    original = PRIOR / "drive/RESULT.json"
    proof = PRIOR / "SOURCE_READBACK.json"
    for path in (proof, original):
        binder.bound_git(base, path, receipt)
    measured = base.read(original)
    assert measured["passed"] and measured["observed_outcome"]["physical_steps"] == 8040
    inherited = base.read(proof)["files"]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [proof, original, receipt, once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Freeze a short correction bank at the audited signed cusp stop", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "cusp", "saved", 600)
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
