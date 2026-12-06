"""Preserve the failed entry and schedule the unused shorter static arms."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
SCOPE = RUNS / HERE.name
ATTEMPT = RUNS / "v2789_static_opening_shorter_pairs"
ATTEMPT_SOURCE = EXP / ATTEMPT.name
WAVE = "phase-v2790-static-shorter-entry-recovery"
DEADLINE = datetime.fromisoformat("2026-12-07T19:24:20+08:00")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


short = load(ATTEMPT_SOURCE / "dispatch.py", "phase_v2790_shorter_config")
ORIGINAL, LAYOUTS, METHODS = short.ORIGINAL, short.LAYOUTS, short.METHODS
PRIOR, QUALIFICATION = short.PRIOR, short.QUALIFICATION
SLOTS, AUDITS = short.original.SLOTS, short.original.AUDITS
slot = short.slot
short.SCOPE, short.original.SCOPE, short.original.HERE = SCOPE, SCOPE, HERE


def bind_case(case):
    global KEY, OUT, GRID
    KEY, OUT, GRID = case, SCOPE / case, PRIOR / case / "grid"
    short.bind_case(case)


def remaining():
    return (DEADLINE - datetime.now(timezone.utc)).total_seconds()


def write_case_readbacks(scope, paths, frozen, save):
    for case in paths:
        target = scope / case / "SOURCE_READBACK.json"
        target.parent.mkdir()
        save(target, frozen.read_bytes())


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert (ATTEMPT / "QUEUE_EXIT").read_text().strip() == "1" and (ATTEMPT / "QUEUE.once").is_file()
    assert (ATTEMPT / "OWNED_CHILD").read_bytes() == b""
    assert all(not (ATTEMPT / case).exists() for case in LAYOUTS)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    helper.OUT, helper.HERE, helper.WAVE = SCOPE, HERE, WAVE
    grid = load(ATTEMPT_SOURCE / "grid.py", "grid")
    sys.modules["grid"] = grid
    inherited, sources, verify = short.bind_inputs(base, helper, indexer, token)

    old_scope = SCOPE / "ENTRY_FAILURE"
    old_failure = old_scope / "drive/FAILURE.json"
    old_failure.parent.mkdir(parents=True)
    console = old_scope / "original-entry.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", short.WAVE, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    assert "FileNotFoundError:" in console.read_text() and f"{LAYOUTS[0]}/SOURCE_READBACK.json" in console.read_text()
    record.save(old_failure, record.transport.encoded({"classification": "technical_setup_failure", "physical_steps": 0,
                                                       "unexecuted": 16, "original_exit": 1}))
    manifest = ATTEMPT / "SOURCE_READBACK.json"
    for name, digest in base.read(manifest)["files"].items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
        assert inherited.setdefault(name, digest) == digest, name
    old_files = [manifest, console, *(ATTEMPT / n for n in ("QUEUE_EXIT", "QUEUE.once", "OWNED_CHILD", "ASSIGNMENTS.json"))]
    failed_receipt = helper.publish(base, "original-entry", old_scope, old_files)
    verify(base, indexer, token, failed_receipt, [old_failure, *old_files])

    once, owner, frozen = (SCOPE / n for n in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources += [once, failed_receipt, *old_files, old_failure,
                *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py"))]
    freeze(base, record, sources, "Create shorter static per-layout outputs before the original unused arms", frozen, inherited)
    write_case_readbacks(SCOPE, LAYOUTS, frozen, record.save)

    gate, held = ROOT / "REVIEW_PENDING", SCOPE / "PRIOR_REVIEW_GATE"
    states = {case: {method: {"classification": "unexecuted"} for method in METHODS} for case in LAYOUTS}
    publications = []
    for label, (case, method) in SLOTS.items():
        if remaining() < 2800:
            break
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            journal = helper.invoke(base, label, "capture", 2400)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = SCOPE / case / method.lower()
        drive = scope / "drive"
        logs = [p for p in (drive / n for n in ("SIGNED_BLOCKS.jsonl", "RECONSTRUCTED_SIGNED_BLOCKS.jsonl", "CAUSAL_AUDIT.json",
                                               "NATIVE_REPLIES.jsonl", "SOURCE_MANIFEST.json")) if p.is_file()]
        receipt = helper.publish(base, label, scope, [once, failed_receipt, frozen, owner, journal, *logs])
        publications.append(receipt)
        result = drive / "RESULT.json"
        release = base.read(receipt)["release_id"]
        if not result.is_file():
            failure = drive / "FAILURE.json"
            verify(base, indexer, token, receipt, [failure])
            states[case][method] = {"classification": "technical_censor", "failure": base.read(failure), "release_id": release}
            break
        audits = [drive / (name + ".json") for name in AUDITS]
        verify(base, indexer, token, receipt, [result, *audits])
        assert all(base.read(path)["passed"] for path in audits)
        outcome = base.read(result)
        assert outcome["layout"] == case and outcome["method"] == method and outcome["stop_native"] == 2200
        states[case][method] = {**outcome, "release_id": release}
        if outcome["classification"] == "technical_censor":
            break
    summary = SCOPE / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"layouts": states, "static_development_slots": 16,
                                                   "new_formal_assignments": 0, "recovered_registry": "V2789",
                                                   "motion_durations": short.DURATIONS}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [*sources, frozen, owner, *publications])
    verify(base, indexer, token, receipt, [summary])


if __name__ == "__main__":
    sys.modules["dispatch"] = sys.modules["__main__"]
    try:
        main()
    except BaseException:
        (SCOPE / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (SCOPE / "QUEUE_EXIT").write_text("0\n")
