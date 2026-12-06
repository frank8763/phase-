"""Freeze the native dynamic continuation and dispatch its six qualified arms."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
SCREEN = RUNS / "v2664_vertical_native_postcross_entry"
MAP = RUNS / "v2663_vertical_common_dynamic_grid"
PARENT = RUNS / "v2599_vertical_native_matched_commitment"
GEOMETRY = RUNS / "v2625_vertical_rpccr_tracking_transfer_geometry"
TRANSFER = RUNS / "v2627_vertical_rpccr_tracker_transfer_physical"
WAVE = "phase-v2666-vertical-native-forward-physical"
ROOTS = {"east": 17315, "west": 12515}
ARMS = {f"{phase}-{method.lower()}": (phase, method)
        for method in ("RPP", "DWA", "MPPI") for phase in ROOTS}
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")
ARM_SECONDS = 1800


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    deadline = time.monotonic() + 14400
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (SCREEN, MAP, PARENT, GEOMETRY, TRANSFER):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    screen_receipt = helper.receipt("phase-v2664-vertical-native-postcross-entry-readout")
    reports = [SCREEN / "drive/RESULT.json", SCREEN / "SOURCE_READBACK.json"]
    for path in reports:
        binder.bound_git(base, path, screen_receipt)
    expected = base.read(reports[0])["phases"]
    inherited = base.read(reports[1])["files"]
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources += [screen_receipt, *reports]
    for phase, tick in ROOTS.items():
        qualification = expected[phase]
        assert qualification["root_native"] == tick and qualification["standalone_brake"]["admitted"]
        assert qualification["methods"]["RP-CCR"]["selected"] is None
        drive = PARENT / f"{phase}-rp-ccr/drive"
        anchor = helper.receipt(f"phase-v2599-vertical-native-matched-commitment-{phase}-rp-ccr-physical")
        physical = (drive / "RESULT.json", *(drive / f"{audit}.json" for audit in AUDITS))
        for path in physical:
            binder.bound_git(base, path, anchor)
            assert base.read(path)["passed"]
        assert base.read(physical[0])["physical_steps"] == tick
        index = indexer.indexed_members(base, anchor, token)
        for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json",
                     "SENSORS.json.gz", "CONTACTS.json.gz"):
            key = str((drive / "vehicle" / name).relative_to(ROOT))
            assert inherited[key] == index[key]
        sources.extend((anchor, *physical))

    audit_source = EXP / "v2623_vertical_preentry_tracking_physical/audit.py"
    audit_receipt = helper.receipt("phase-v2627-vertical-rpccr-tracker-transfer-physical-east-physical")
    context = TRANSFER / "SOURCE_READBACK.json"
    binder.bound_git(base, context, audit_receipt)
    audited_sources = base.read(context)["files"]
    for path in (audit_source, audit_source.with_name("dispatch.py"), audit_source.with_name("run.py"),
                 EXP / TRANSFER.name / "engine.py"):
        key = str(path.relative_to(ROOT))
        assert inherited.setdefault(key, audited_sources[key]) == audited_sources[key]
    sources.extend((context, audit_receipt))
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = sorted(set(sources + [once]))
    freeze(base, record, sources, "Freeze the six qualified native dynamic continuations", remote, inherited)

    states = {f"{phase}-rp-ccr": {"classification": "unexecuted", "reason": "native_search_cap"}
              for phase in ROOTS}
    states.update({label: {"classification": "unexecuted"} for label in ARMS})
    receipts = []
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    for label, (phase, method) in ARMS.items():
        proof = expected[phase]["methods"][method]["selected"]
        if proof is None or proof["motion_native"] != 800:
            states[label]["reason"] = "no_qualified_saved_root_entry"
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
        for path in (result, *(drive / f"{audit}.json" for audit in AUDITS)):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        states[label] = {**base.read(result), "release_id": base.read(receipt)["release_id"]}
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
