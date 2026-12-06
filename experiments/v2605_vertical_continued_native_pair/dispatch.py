"""Launch the next audited physical segment from each qualified full-stop root."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2605-vertical-continued-native-pair"
SOURCE = RUNS / "v2604_vertical_stopped_native_continuation"
SOURCE_TAG = "phase-v2604-vertical-stopped-native-continuation-readout"
PARENT = RUNS / "v2602_vertical_native_2600_pair"
PARENT_TAG = "phase-v2602-vertical-native-2600-pair"
ARMS = {"west-rpp": "RPP", "west-dwa": "DWA"}
BLOCK = 1600
STOP = 2200
PRIOR_END = 11715


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (SOURCE, PARENT):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    selection_file = SOURCE / "drive/RESULT.json"
    source_manifest = SOURCE / "SOURCE_READBACK.json"
    receipt = helper.receipt(SOURCE_TAG)
    for path in (selection_file, source_manifest):
        binder.bound_git(base, path, receipt)
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources.extend((selection_file, source_manifest, receipt))
    inherited = base.read(source_manifest)["files"]
    assignments = {}
    screen = base.read(selection_file)
    assert screen["completed"] and screen["roots"]["RP-CCR"]["status"] == "native_refusal"
    for label, method in ARMS.items():
        root = screen["roots"][method]
        assert root["eligible_durations"] == [BLOCK] and root["root_native"] == PRIOR_END
        drive = PARENT / label / "drive"
        closed_parent = helper.receipt(f"{PARENT_TAG}-{label}-physical")
        indexed = indexer.indexed_members(base, closed_parent, token)
        metadata = [drive / (name + ".json") for name in (
            "DECISION", "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
        for path in metadata:
            binder.bound_git(base, path, closed_parent)
        sources.extend((closed_parent, *metadata))
        for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json",
                     "SENSORS.json.gz", "CONTACTS.json.gz"):
            path = drive / "vehicle" / name
            key = str(path.relative_to(ROOT))
            assert indexed[key] == inherited[key], key
        assignments[label] = {"method": method, "classification": "unexecuted", "prior_native": PRIOR_END,
                              "planned_continuation_native": BLOCK}
    assignments["west-rp-ccr"] = {"method": "RP-CCR", "classification": "unexecuted",
                                  "reason": "RPCCR_LIVE_PROFILE_REJECTED:ANALYTICAL_SEARCH_CAP"}
    sources.extend(EXP / path for path in ("v2599_vertical_native_matched_commitment/dispatch.py",
                    "v2599_vertical_native_matched_commitment/run.py", "v2602_vertical_native_2600_pair/dispatch.py"))
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    ledger, once, remote = (OUT / name for name in ("ASSIGNMENTS.json", "QUEUE.once", "SOURCE_READBACK.json"))
    record.save(ledger, record.transport.encoded(assignments))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = sorted(set(sources + [ledger, once]))
    freeze(base, record, sources, "Freeze the next physical west commitments from the audited stops", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    archives = []
    for label in ARMS:
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 1500)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        drive = scope / "drive"
        extras = [drive / name for name in ("APPROACH_CERTIFICATES.jsonl", "REFUGE_CERTIFICATES.jsonl",
                  "NEXT_DECISION.json", "SOURCE_MANIFEST.json", "CAUSAL_AUDIT.json") if (drive / name).is_file()]
        receipt = helper.publish(base, label + "-physical", scope,
                                 [*sources, remote, console, OUT / "OWNED_CHILD", *extras])
        archives.append(receipt)
        result = drive / "RESULT.json"
        if result.is_file():
            for path in (result, *(drive / (name + ".json") for name in (
                "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"))):
                binder.bound_git(base, path, receipt)
                assert base.read(path)["passed"]
            assignments[label].update(base.read(result))
        else:
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            assignments[label].update(classification="technical_censor", failure=base.read(failure))
        assignments[label]["release_id"] = base.read(receipt)["release_id"]
        if assignments[label]["classification"] == "technical_censor":
            break
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"arms": assignments, "new_formal_assignments": 0}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [ledger, once, remote, *archives])
    binder.bound_git(base, summary, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
