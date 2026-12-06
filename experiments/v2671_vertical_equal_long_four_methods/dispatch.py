"""Dispatch eight prospectively registered long-block slots by phase."""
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
ORIGINAL = RUNS / "v2666_vertical_native_forward_physical"
RECOVERY = RUNS / "v2667_vertical_native_audit_recovery"
BASELINES = RUNS / "v2668_vertical_native_forward_remaining"
ENTRY = RUNS / "v2669_vertical_rpccr_production_entry"
GEOMETRY = RUNS / "v2670_prospective_four_method_layouts"
STATIC_REFERENCE = RUNS / "v2672_prospective_static_reference"
WAVE = "phase-v2671-vertical-equal-long-four-methods"
ARMS = {f"{phase}-{method.lower()}": (phase, method) for phase in ("east", "west")
        for method in ("RP-CCR", "RPP", "DWA", "MPPI")}
ARM_SECONDS = 2400
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    deadline = time.monotonic() + 25200
    os.chdir(ROOT)
    upstream = (
        (BASELINES, "phase-v2668-vertical-native-forward-remaining", "summary", "SUMMARY/drive/RESULT.json"),
        (ENTRY, "phase-v2669-vertical-rpccr-production-entry", "readout", "drive/RESULT.json"),
        (GEOMETRY, "phase-v2670-prospective-four-method-layouts", "readout", "drive/RESULT.json"),
    )
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope, unit, _, _ in upstream:
        while not (scope / "QUEUE_EXIT").is_file():
            if subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode:
                raise RuntimeError(f"{scope.name} has no active owner or terminal state")
            time.sleep(5)
        closed(scope)
    while not (STATIC_REFERENCE / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2672-prospective-static-reference"]).returncode:
            break
        time.sleep(5)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py", "block_policy.py")]
    for scope, unit, label, result in upstream:
        receipt = helper.receipt(f"{unit}-{label}")
        report = scope / result
        binder.bound_git(base, report, receipt)
        sources.extend((receipt, report))
    eligibility = base.read(ENTRY / "drive/RESULT.json")["phases"]
    inherited = {}
    for scope, unit, step, _ in upstream[:2]:
        receipt = helper.receipt(f"{unit}-{step}")
        source = scope / "SOURCE_READBACK.json"
        binder.bound_git(base, source, receipt)
        sources.append(source)
        for name, sha in base.read(source)["files"].items():
            assert inherited.setdefault(name, sha) == sha, name
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze the equal long-block four-method dynamic comparison", remote, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {label: {"phase": phase, "method": method, "classification": "unexecuted"}
              for label, (phase, method) in ARMS.items()}
    receipts = []
    for label, (phase, _) in ARMS.items():
        expected = eligibility[phase]
        if expected["selected"] is None or not expected["standalone_brake"]["admitted"]:
            states[label]["reason"] = "no_independently_qualified_rpccr_entry"
            continue
        if time.monotonic() + ARM_SECONDS + 300 > deadline:
            states[label]["reason"] = "remaining_wave_time"
            break
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", ARM_SECONDS)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        drive = scope / "drive"
        extras = [drive / name for name in ("CAUSAL_AUDIT.json", "NATIVE_REPLIES.jsonl", "TRACKING_BLOCKS.jsonl",
                                           "SOURCE_MANIFEST.json") if (drive / name).is_file()]
        receipt = helper.publish(base, f"{label}-physical", scope,
                                 [*sources, remote, console, OUT / "OWNED_CHILD", *extras])
        receipts.append(receipt)
        report = drive / "RESULT.json"
        if not report.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            states[label].update(classification="technical_censor", failure=base.read(failure))
            break
        for path in (report, *(drive / f"{name}.json" for name in AUDITS)):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        states[label].update(base.read(report), release_id=base.read(receipt)["release_id"])
        if states[label]["classification"] == "technical_censor":
            break
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"arms": states, "new_formal_assignments": 0}))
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
