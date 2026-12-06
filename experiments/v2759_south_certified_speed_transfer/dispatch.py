"""Run the four fixed south speed-transfer slots after the pilot."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PARENT = RUNS / "v2746_south_dynamic_paired_transfer"
PARENT_WAVE = "phase-v2746-south-dynamic-paired-transfer"
SCREEN = RUNS / "v2756_admitted_prefix_speed_screen"
SCREEN_WAVE = "phase-v2756-admitted-prefix-speed-screen"
WAVE = "phase-v2759-south-certified-speed-transfer"
PREDECESSORS = ('phase-v2757-certified-speed-selection-pilot', 'phase-v2758-pilot-positive-stopped-root-screen')
LAYOUT = "south"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


registered = load(EXP / PARENT.name / "dispatch.py", "phase_v2757_frozen_design")
ANCHORS, GRID, MOVING, ROOT_TICKS, STRIP, ZERO = (
    registered.ANCHORS, registered.GRID, registered.MOVING, registered.ROOT_TICKS, registered.STRIP, registered.ZERO)
ARMS = {label: value for label, value in registered.ARMS.items() if value[1] in ("RP-CCR", "RP-CCR-AXIS")}
AUDITS = ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_limit = time.monotonic() + 23700
    while any(subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0
              for unit in (*PREDECESSORS, SCREEN_WAVE)):
        assert time.monotonic() < wait_limit
        time.sleep(8)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(PARENT)
    closed(SCREEN)
    deadline = time.monotonic() + 12000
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
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]

    def bind(tag, *paths):
        receipt = helper.receipt(tag)
        index = indexer.indexed_members(base, receipt, token)
        for path in paths:
            proof = binder.bound_git(base, path, receipt)
            key = str(path.relative_to(ROOT))
            assert index[key] == proof["git_readback"]["files"][key]
        sources.extend((receipt, *paths))

    pilot = RUNS / "v2757_certified_speed_selection_pilot"
    closed(pilot)
    pilot_result, pilot_source = (pilot / name for name in ("SUMMARY/drive/RESULT.json", "SOURCE_READBACK.json"))
    bind(PREDECESSORS[0] + "-summary", pilot_result, pilot_source)
    assert not any(row["classification"] == "technical_censor" for row in base.read(pilot_result)["arms"].values())
    selector = EXP / pilot.name / "run.py"
    selector_name = str(selector.relative_to(ROOT))
    assert binder.digest(record, selector) == base.read(pilot_source)["files"][selector_name]
    sources.append(selector)
    if LAYOUT == "west":
        previous = RUNS / "v2759_south_certified_speed_transfer"
        closed(previous)
        earlier = previous / "SUMMARY/drive/RESULT.json"
        bind(PREDECESSORS[1] + "-summary", earlier)
        assert not any(row["classification"] == "technical_censor" for row in base.read(earlier)["arms"].values())
    source, summary = (PARENT / name for name in ("SOURCE_READBACK.json", "SUMMARY/drive/RESULT.json"))
    bind(PARENT_WAVE + "-summary", source, summary, PARENT / "ASSIGNMENTS.json")
    screening = SCREEN / "drive/RESULT.json"
    bind(SCREEN_WAVE + "-readout", screening)
    archived = base.read(summary)["arms"]
    stages = base.read(screening)["layouts"][LAYOUT]
    ready = all(row["status"] == "screened" for row in stages.values())
    ready = ready and any(segment["eligible"] for row in stages.values() for segment in row["segments"])
    assert all([archived[label]["phase"], archived[label]["method"]] == list(info) for label, info in ARMS.items())
    inherited = base.read(source)["files"]
    if ready:
        for name, digest in inherited.items():
            assert binder.digest(record, ROOT / name) == digest, name
        for label in ARMS:
            drive = PARENT / label / "drive"
            bind(f"{PARENT_WAVE}-{label}", drive / "RESULT.json", *(drive / name for name in AUDITS))
            assert archived[label]["classification"] in ("strict_arrival", "safety_refusal", "other_nonarrival")
    once, frozen, owner, plan = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD", "ASSIGNMENTS.json"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    record.save(plan, record.transport.encoded({"arms": ARMS, "new_private_certificate_per_admitted_decision": 1, "entry_admitted": ready}))
    sources.extend((once, plan))
    freeze(base, record, sources, "Freeze the paired certified-speed transfer against the original south history",
           frozen, inherited if ready else {})
    states = {label: {"phase": phase, "method": method, "classification": "unexecuted"}
              for label, (phase, method) in ARMS.items()}
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    publications = []
    for label in ARMS if ready else ():
        if time.monotonic() + 2600 > deadline:
            break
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
        drive = scope / "drive"
        terminal = drive / "RESULT.json"
        details = drive / "SPEED_SELECTION.json"
        if terminal.is_file():
            with (drive / "DECISIONS.jsonl").open() as stream:
                entries = [json.loads(line) for line in stream]
            candidates = [row for row in entries if row["kind"] in ("speed_candidate", "speed_candidate_error")]
            record.save(details, record.transport.encoded({
                "additional_certificates_attempted": len(candidates),
                "speed_candidates_executed": sum(row.get("selected", False) for row in candidates),
                "speed_candidate_errors": sum(row["kind"] == "speed_candidate_error" for row in candidates),
            }))
        extras = [drive / name for name in ("DECISIONS.jsonl", "RECONSTRUCTED_DECISIONS.jsonl", "NATIVE_REPLIES.jsonl",
                  "SOURCE_MANIFEST.json", "SPEED_SELECTION.json") if (drive / name).is_file()]
        receipt = helper.publish(base, label, scope, [*sources, frozen, owner, console, *extras])
        publications.append(receipt)
        state = states[label]
        state["release_id"] = base.read(receipt)["release_id"]
        if not terminal.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            state.update(classification="technical_censor", failure=base.read(failure))
            break
        for path in (terminal, details, *(drive / name for name in AUDITS)):
            binder.bound_git(base, path, receipt)
        assert all(base.read(drive / name)["passed"] for name in AUDITS)
        state.update(base.read(terminal), speed_selection=base.read(details), original=archived[label])
        if state["speed_selection"]["speed_candidate_errors"]:
            state.update(observed_classification=state["classification"], classification="technical_censor")
        if state["classification"] == "technical_censor":
            break
    result = OUT / "SUMMARY/drive/RESULT.json"
    result.parent.mkdir(parents=True)
    record.save(result, record.transport.encoded({"entry_admitted": ready, "arms": states, "new_formal_assignments": 0}))
    receipt = helper.publish(base, "summary", result.parent.parent, [once, frozen, owner, plan, *publications])
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
