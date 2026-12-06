"""Freeze the shared stopped root and three native whole-suffix arms."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2658_staggered_rpccr_terminal_physical"
APPROACH = RUNS / "v2645_staggered_matched_reverse_physical/approach"
REFERENCE = RUNS / "v2637_staggered_signed_reference_physical/drive"
WAVE = "phase-v2659-staggered-static-matched-full"
ARMS = {"rpp": "RPP", "dwa-signed": "DWA-SIGNED-SAMPLER", "mppi": "MPPI-FIRST-ADMITTED-OF-12"}


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (REFERENCE.parent, PRIOR, RUNS / "v2651_staggered_mppi_live_reverse"):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE

    qualified = helper.receipt("phase-v2658-staggered-rpccr-terminal-physical-rpccr-physical")
    reference = helper.receipt("phase-v2637-staggered-signed-reference-physical-readout")
    screen = PRIOR / "rpccr/drive/RESULT.json"
    manifest = PRIOR / "SOURCE_READBACK.json"
    frozen_blocks = REFERENCE / "SIGNED_BLOCKS.jsonl"
    for path, receipt in ((screen, qualified), (manifest, qualified), (frozen_blocks, reference)):
        binder.bound_git(base, path, receipt)
    assert base.read(screen)["classification"] == "strict_arrival"
    mppi_receipt = helper.receipt("phase-v2651-staggered-mppi-live-reverse-mppi-physical")
    mppi_proof = RUNS / "v2651_staggered_mppi_live_reverse/mppi/drive/MATCHED_REVERSE_AUDIT.json"
    binder.bound_git(base, mppi_proof, mppi_receipt)
    assert base.read(mppi_proof)["measured_reverse_progress"]
    inherited = base.read(manifest)["files"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    indexed = indexer.indexed_members(base, reference, token)
    for name in ("NATIVE_TRACE.npz", "SENSORS.json.gz"):
        path = str((REFERENCE / "vehicle" / name).relative_to(ROOT))
        inherited[path] = indexed[path]
    for path, sha in inherited.items():
        assert binder.digest(record, ROOT / path) == sha, path

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    paired = EXP / "v2645_staggered_matched_reverse_physical"
    paired_index = helper.receipt("phase-v2645-staggered-matched-reverse-physical-rpp-physical")
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources.extend((once, qualified, reference, manifest, screen, frozen_blocks, paired_index, mppi_receipt, mppi_proof))
    for path in (paired / "dispatch.py", paired / "run.py", APPROACH / "drive/RESULT.json",
                 APPROACH / "drive/SIGNED_REQUESTS.json"):
        binder.bound_git(base, path, paired_index)
        sources.append(path)
    freeze(base, record, sources, "Freeze three native whole-route arms and conditional RP-CCR comparator", remote, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    for label in ARMS:
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 2400)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        reports = [scope / "drive" / name for name in ("SIGNED_BLOCKS.jsonl", "RECONSTRUCTED_SIGNED_BLOCKS.jsonl",
                   "CAUSAL_AUDIT.json", "NATIVE_DECISIONS.jsonl",
                   "TRAJECTORY_AUDIT.json", "SOURCE_MANIFEST.json") if (scope / "drive" / name).is_file()]
        receipt = helper.publish(base, f"{label}-physical", scope, [*sources, remote, console, OUT / "OWNED_CHILD", *reports])
        result = scope / "drive/RESULT.json"
        binder.bound_git(base, result, receipt)
        assert base.read(result)["passed"]
        for path in reports:
            binder.bound_git(base, path, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
