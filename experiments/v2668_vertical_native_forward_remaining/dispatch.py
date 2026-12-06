"""Continue the unused qualified dynamic arms after verified audit recovery."""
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
RECOVERY = RUNS / "v2667_vertical_native_audit_recovery"
ORIGINAL = RUNS / "v2666_vertical_native_forward_physical"
WAVE = "phase-v2668-vertical-native-forward-remaining"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    deadline = time.monotonic() + 12600
    os.chdir(ROOT)
    while not (RECOVERY / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2667-vertical-native-audit-recovery.service"]).returncode:
            raise RuntimeError("The audit recovery has no active owner or terminal state")
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(RECOVERY)
    original = load(EXP / ORIGINAL.name / "dispatch.py")
    arms = [label for label in original.ARMS if label != "east-rpp"]
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    recovered = helper.receipt("phase-v2667-vertical-native-audit-recovery-readout")
    audit_reports = [RECOVERY / f"recovery/drive/{name}.json" for name in ("RESULT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
    for path in audit_reports:
        binder.bound_git(base, path, recovered)
        assert base.read(path)["passed"]
    assert base.read(audit_reports[0])["original_classification"] == "technical_censor"
    old_receipt = helper.receipt("phase-v2666-vertical-native-forward-physical-summary")
    old_summary = ORIGINAL / "SUMMARY/drive/RESULT.json"
    binder.bound_git(base, old_summary, old_receipt)
    states = base.read(old_summary)["arms"]
    assert states["east-rpp"]["classification"] == "technical_censor"
    assert all(states[label]["classification"] == "unexecuted" for label in arms)
    inherited = base.read(ORIGINAL / "SOURCE_READBACK.json")["files"]
    for path in (EXP / RECOVERY.name / "run.py", EXP / RECOVERY.name / "dispatch.py"):
        proof = binder.bound_git(base, path, recovered)
        inherited[str(path.relative_to(ROOT))] = proof["git_readback"]["files"][str(path.relative_to(ROOT))]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [*(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")), once,
               recovered, old_receipt, old_summary, *audit_reports]
    freeze(base, record, sources, "Bind the five unused dynamic arms to the verified audit repair", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    receipts = []
    for label in arms:
        if time.monotonic() + original.ARM_SECONDS + 300 > deadline:
            states[label]["reason"] = "remaining_wave_time"
            break
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", original.ARM_SECONDS)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        drive = scope / "drive"
        extras = [drive / name for name in ("CAUSAL_AUDIT.json", "NATIVE_REPLIES.jsonl",
                                           "TRACKING_BLOCKS.jsonl", "SOURCE_MANIFEST.json")
                  if (drive / name).is_file()]
        receipt = helper.publish(base, f"{label}-physical", scope,
                                 [*sources, remote, console, OUT / "OWNED_CHILD", *extras])
        receipts.append(receipt)
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            states[label] = {"classification": "technical_censor", "failure": base.read(failure)}
            break
        for path in (result, *(drive / f"{audit}.json" for audit in original.AUDITS)):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        states[label] = {**base.read(result), "release_id": base.read(receipt)["release_id"]}
        if states[label]["classification"] == "technical_censor":
            break
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"arms": states, "east_rpp_saved_audit": base.read(audit_reports[0]),
                                                   "new_formal_assignments": 0}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [once, remote, *receipts])
    binder.bound_git(base, summary, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
