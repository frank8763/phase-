"""Freeze same-root forward prefix and the bounded MPPI native-budget policy."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2646_staggered_native_search_diagnosis"
REFERENCE = RUNS / "v2637_staggered_signed_reference_physical/drive"
WAVE = "phase-v2651-staggered-mppi-live-reverse"
ARMS = ("mppi",)


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (REFERENCE.parent, PRIOR, RUNS / "v2650_staggered_rpccr_full_stop_input"):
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

    qualified = helper.receipt("phase-v2646-staggered-native-search-diagnosis-readout")
    reference = helper.receipt("phase-v2637-staggered-signed-reference-physical-readout")
    screen = PRIOR / "drive/RESULT.json"
    manifest = PRIOR / "SOURCE_READBACK.json"
    frozen_blocks = REFERENCE / "SIGNED_BLOCKS.jsonl"
    for path, receipt in ((screen, qualified), (manifest, qualified), (frozen_blocks, reference)):
        binder.bound_git(base, path, receipt)
    rows = base.read(screen)["roots"]["reverse_entry"]["MPPI"]["counts"]["mission_suffix"]
    assert rows["queries"] == 12 and rows["qualified_signed_progress"] > 0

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
    prior_screen = RUNS / "v2636_staggered_signed_tracking_reserve/drive"
    segment = base.read(prior_screen / "RESULT.json")["selected"]["segments"][0]
    assert (segment["gear"], segment["motion_native"], segment["stop_native"]) == (1, 1210, 2200)
    requests = base.read(prior_screen / "SIGNED_REQUESTS.json")[:3410]
    approach = OUT / "approach/drive"
    approach.mkdir(parents=True)
    first = approach / "RESULT.json"
    commands = approach / "SIGNED_REQUESTS.json"
    record.save(first, record.transport.encoded({"selected": {"moving_native": 1210, "segments": [segment]}}))
    record.save(commands, record.transport.encoded(requests))
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources.extend((once, qualified, reference, manifest, screen, frozen_blocks, first, commands))
    paired = EXP / "v2645_staggered_matched_reverse_physical"
    paired_index = helper.receipt("phase-v2645-staggered-matched-reverse-physical-rpp-physical")
    for name in ("dispatch.py", "run.py"):
        path = paired / name
        binder.bound_git(base, path, paired_index)
        sources.append(path)
    sources.append(paired_index)
    freeze(base, record, sources, "Freeze live MPPI reverse with the registered first-admitted native budget", remote, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    for label in ARMS:
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 1200)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        reports = [scope / "drive" / name for name in ("SIGNED_BLOCKS.jsonl", "RECONSTRUCTED_SIGNED_BLOCKS.jsonl",
                   "NATIVE_MPPI_TRIALS.json", "MATCHED_REVERSE_AUDIT.json", "CAUSAL_AUDIT.json",
                   "TRAJECTORY_AUDIT.json", "SOURCE_MANIFEST.json") if (scope / "drive" / name).is_file()]
        receipt = helper.publish(base, f"{label}-physical", scope, [*sources, remote, console, OUT / "OWNED_CHILD", *reports])
        result = scope / "drive/RESULT.json"
        binder.bound_git(base, result, receipt)
        assert base.read(result)["passed"]
        for path in reports:
            binder.bound_git(base, path, receipt)
        proof = scope / "drive/MATCHED_REVERSE_AUDIT.json"
        assert base.read(proof)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
