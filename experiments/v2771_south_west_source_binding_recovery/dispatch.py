"""Verify the partial entry and the full original native source manifests."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
FAILED = RUNS / "v2770_south_west_stopped_root_qualification"
FAILED_WAVE = "phase-v2770-south-west-stopped-root-qualification"
WAVE = "phase-v2771-south-west-source-binding-recovery"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCOPES = load(EXP / FAILED.name / "dispatch.py").SCOPES
DWA_SOURCE = "runs/v1675_dwa_reference_intake/upstream/PathPlanning/DynamicWindowApproach/dynamic_window_approach.py"
DWA_CONFIG = "runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", FAILED_WAVE]).returncode != 0
    assert (FAILED / "QUEUE_EXIT").read_text().strip() == "1" and (FAILED / "QUEUE.once").is_file()
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    entry_failure = [OUT / name for name in ("ENTRY_FAILURE_QUEUE_EXIT", "ENTRY_FAILURE_DISPATCH.py", "ENTRY_FAILURE.console.jsonl")]
    assert entry_failure[0].read_text().strip() == "1" and not (OUT / "QUEUE.once").exists()
    sources.extend(entry_failure)
    partial = FAILED / "south_positive/positive-rp-ccr"
    failed = FAILED / "drive/FAILURE.json"
    state = FAILED / "SCREEN_DISPOSITIONS.json"
    original = FAILED / "SOURCE_READBACK.json"
    receipts = [partial / arm / name for arm in ("rp-ccr", "rp-ccr-axis", "rpp")
                for name in ("PROPOSALS.json", "CANDIDATES.jsonl")]
    scope = helper.receipt(FAILED_WAVE + "-readout")
    index = indexer.indexed_members(base, scope, token)
    assert base.read(state) == {"south_positive": "technical_censor", "west_negative": "unexecuted"}
    assert DWA_SOURCE in base.read(failed)["error"]
    assert not (partial / "dwa/PROPOSALS.json").exists() and not (partial / "mppi").exists()
    assert not (FAILED / "west_negative").exists()
    inherited = dict(base.read(original)["files"])
    for path in (original, state, failed):
        proof = binder.bound_git(base, path, scope)
        name = str(path.relative_to(ROOT))
        assert inherited.setdefault(name, index[name]) == index[name] == proof["git_readback"]["files"][name]
    for path in receipts:
        name = str(path.relative_to(ROOT))
        assert inherited.setdefault(name, index[name]) == index[name] == binder.digest(record, path), name
    sources.extend([scope, original, state, failed, *receipts])
    for root, unit, arm, _ in SCOPES.values():
        previous = root / "SOURCE_READBACK.json"
        receipt = helper.receipt(f"{unit}-{arm}")
        original_index = indexer.indexed_members(base, receipt, token)
        proof = binder.bound_git(base, previous, receipt)
        key = str(previous.relative_to(ROOT))
        assert original_index[key] == proof["git_readback"]["files"][key]
        for name, digest in base.read(previous)["files"].items():
            assert inherited.setdefault(name, digest) == digest
        sources.extend([previous, receipt])
    assert DWA_SOURCE in inherited and DWA_CONFIG in inherited
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Restore the complete frozen native sources and reuse the south replies", frozen, inherited)
    for path in receipts:
        name = str(path.relative_to(ROOT))
        assert base.read(frozen)["files"][name] == index[name]
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 1800)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    files = sorted(OUT.glob("*/*/*/PROPOSALS.json")) + sorted(OUT.glob("*/*/*/CANDIDATES.jsonl"))
    files.extend(sorted(OUT.glob("*/RESULT.json")))
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, *files])
    verified = indexer.indexed_members(base, receipt, token)
    for path in (*files, result if result.is_file() else result.with_name("FAILURE.json")):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert verified[name] == proof["git_readback"]["files"][name]
    value = base.read(result)
    assert set(value["roots"]) == set(SCOPES) and value["new_vehicle_steps"] == value["new_physical_replay_steps"] == 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
