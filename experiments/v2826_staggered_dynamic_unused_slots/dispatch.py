"""Execute only the unused dynamic assignments after independent audit recovery."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2824_north_offset_dynamic_pair"
RECOVERY = RUNS / "v2825_staggered_positive_audit_recovery"
WAVE = "phase-v2826-staggered-dynamic-unused-slots"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


original = load(EXP / PRIOR.name / "dispatch.py", "phase_v2826_registered_inputs")
ANCHORS, ARMS, GRID = original.ANCHORS, original.ARMS, original.GRID
MOVING, ROOT_TICKS, STRIP, ZERO = original.MOVING, original.ROOT_TICKS, original.STRIP, original.ZERO
AUDITS, ARM_SECONDS = original.AUDITS, original.ARM_SECONDS


def main():
    assert os.sched_getaffinity(0) == {5}
    for folder in (PRIOR, RECOVERY):
        assert (folder / "QUEUE_EXIT").read_text().strip() == "0"
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    cutoff = datetime.fromisoformat(base.read(PRIOR / "PRECLAIM_FAILURE_01/RESULT.json")["cutoff"])
    previous = PRIOR / "SUMMARY/drive/RESULT.json"
    plan = PRIOR / "ASSIGNMENTS.json"
    prior_source = PRIOR / "SOURCE_READBACK.json"
    summary_receipt = helper.receipt("phase-v2824-north-offset-dynamic-pair-summary")
    inherited = verify(base, indexer, token, summary_receipt, [previous, plan, prior_source])
    inherited.update(base.read(prior_source)["files"])
    recovered = RECOVERY / "drive/RESULT.json"
    audit = RECOVERY / "drive/TRAJECTORY_AUDIT.json"
    recovery_receipt = helper.receipt("phase-v2825-staggered-positive-audit-recovery-audit")
    inherited.update(verify(base, indexer, token, recovery_receipt, [recovered, audit]))
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    earlier = base.read(previous)["arms"]
    recovered_result = base.read(recovered)
    assert earlier["positive-rp-ccr"]["classification"] == "technical_censor"
    assert recovered_result["classification"] == "safety_refusal"
    assert recovered_result["physical_steps"] == 5495 and base.read(audit)["passed"]
    assert base.read(plan)["order"] == list(ARMS)
    unused = {label: earlier[label] for label in ARMS if earlier[label]["classification"] == "unexecuted"}
    assert len(unused) == 9 and "positive-rp-ccr" not in unused
    assert all(not (PRIOR / label).exists() for label in unused)
    assert (cutoff - datetime.now(timezone.utc)).total_seconds() >= ARM_SECONDS + 180

    once, owner, source = (OUT / name for name in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources += [once, plan, previous, prior_source, summary_receipt, recovered, audit, recovery_receipt]
    freeze(base, record, sources, "Freeze the nine unused staggered dynamic slots after saved-tape audit recovery",
           source, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    receipts = []
    for label, state in unused.items():
        if (cutoff - datetime.now(timezone.utc)).total_seconds() < ARM_SECONDS + 180:
            break
        with base.locks():
            assert "V2826" in gate.read_text() and not held.exists()
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", ARM_SECONDS)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        drive = scope / "drive"
        files = [drive / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl",
                 "RECONSTRUCTED_DECISIONS.jsonl", "SOURCE_MANIFEST.json") if (drive / name).is_file()]
        receipt = helper.publish(base, label, scope, [once, plan, source, owner, console, *files])
        receipts.append(receipt)
        state["release_id"] = base.read(receipt)["release_id"]
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            verify(base, indexer, token, receipt, [failure])
            state.update(classification="technical_censor", failure=base.read(failure))
            break
        audits = [drive / name for name in AUDITS]
        verify(base, indexer, token, receipt, [result, *audits])
        assert all(base.read(path)["passed"] for path in audits)
        outcome = base.read(result)
        assert (outcome["phase"], outcome["method"]) == ARMS[label]
        assert outcome["stop_native"] == 2200
        state.update(outcome)
        if state["classification"] == "technical_censor":
            break
    result = OUT / "SUMMARY/drive/RESULT.json"
    result.parent.mkdir(parents=True)
    record.save(result, record.transport.encoded({
        "original_assignment_count": 10, "new_formal_assignments": 0, "continued_slots": unused,
        "original_positive_rp_ccr": earlier["positive-rp-ccr"],
        "read_only_positive_rp_ccr": recovered_result, "read_only_recovery_release": base.read(recovery_receipt)["release_id"],
    }))
    receipt = helper.publish(base, "summary", result.parent.parent, [*sources, source, owner, *receipts])
    verify(base, indexer, token, receipt, [result])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
