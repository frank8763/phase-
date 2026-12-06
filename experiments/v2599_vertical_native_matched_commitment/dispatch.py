"""Freeze the qualified fixed-length physical arms and close each independently."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2599-vertical-native-matched-commitment"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


qualified = load(EXP / "v2598_vertical_equal_native_proposal/dispatch.py")
approach = load(EXP / "v2596_vertical_axis_envelope_physical/dispatch.py")
EPISODES, ROUTE, DURATIONS = qualified.EPISODES, qualified.ROUTE, qualified.DURATIONS
CASE, PARENT, ROOTS = qualified.CASE, qualified.PARENT, qualified.ROOTS
screen, saved = qualified.screen, approach.saved
KEY, PHASES, FLOOR, STOP, WAIT_SECONDS = saved.KEY, saved.PHASES, saved.FLOOR, saved.STOP, saved.WAIT_SECONDS
STATIC, PARTITION, PRIOR, REFERENCE = saved.STATIC, saved.PARTITION, saved.PRIOR, saved.REFERENCE
LATER, LATEST, CONTRAST, SCREEN, OBSERVATION = saved.LATER, saved.LATEST, saved.CONTRAST, saved.SCREEN, saved.OBSERVATION
ORACLE, PATH, CHECKPOINTS = saved.ORACLE, saved.PATH, saved.CHECKPOINTS
REFUGES, ROOT_NATIVE, STOPPED = approach.REFUGES, approach.ROOT_NATIVE, approach.STOPPED
ANCHOR, TRANSFER, scope_for = approach.ANCHOR, approach.TRANSFER, approach.scope_for
BLOCK = 3400
METHODS = ("RP-CCR", "DWA", "RPP", "MPPI")
ARMS = {f"{phase}-{method.lower()}": (phase, method) for phase in EPISODES for method in METHODS}
READY = ("east-rp-ccr", "east-dwa", "west-rp-ccr", "west-dwa", "west-rpp")
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 7800
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (qualified.OUT, approach.OUT):
        assert (scope / "QUEUE.once").is_file()
        verify_closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    screen_receipt = helper.receipt(f"{qualified.WAVE}-readout")
    diagnosis = qualified.OUT / "drive/RESULT.json"
    registered = base.read(diagnosis)
    assert registered["completed"] and registered["new_physical_steps"] == 0
    source = {HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")}
    source.update((EXP / "v2598_vertical_equal_native_proposal/dispatch.py",
                   EXP / "v2596_vertical_axis_envelope_physical/dispatch.py", screen_receipt, diagnosis))
    inherited = {}
    original = qualified.OUT / "SOURCE_READBACK.json"
    binder.bound_git(base, original, screen_receipt)
    binder.bound_git(base, diagnosis, screen_receipt)
    source.add(original)
    inherited.update(base.read(original)["files"])
    for phase in EPISODES:
        receipt = helper.receipt(f"{approach.WAVE}-{phase}-physical")
        proof = approach.OUT / "SOURCE_READBACK.json"
        binder.bound_git(base, proof, receipt)
        source.update((proof, receipt))
        for name, sha in base.read(proof)["files"].items():
            if not name.startswith("docs/"):
                assert inherited.get(name, sha) == sha
                inherited[name] = sha
        task = PRIOR / scope_for(phase)
        assert all(str((task / name).relative_to(ROOT)) in inherited for name in ("TASK.json", "PUBLIC_MAP.json"))
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    selection = {}
    for label, (phase, method) in ARMS.items():
        entry = registered["phases"][phase]["proposals"][method]
        test = entry["horizons"].get(str(BLOCK), {})
        selection[label] = {"phase": phase, "method": method, "motion_native": BLOCK,
                            "eligible": bool(test.get("followup_eligible")),
                            "classification": "unexecuted", "screen_status": entry["status"],
                            "screen_admitted": test.get("proof", {}).get("admitted"),
                            "modeled_progress_m": test.get("modeled_distance_reduction_m")}
    assert tuple(label for label, result in selection.items() if result["eligible"]) == READY
    ledger = OUT / "ASSIGNMENTS.json"
    record.save(ledger, record.transport.encoded(selection))
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source.update((once, ledger))
    source = sorted(source)
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, source, "Freeze matched 3400-step physical checks of native proposals", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    closures = []
    for label in READY:
        if time.monotonic() + 1700 > deadline:
            break
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 1400)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        drive = scope / "drive"
        extras = [drive / name for name in ("APPROACH_CERTIFICATES.jsonl", "REFUGE_CERTIFICATES.jsonl",
                  "DECISION.json", "PREFLIGHT.json", "SOURCE_MANIFEST.json", "CAUSAL_AUDIT.json") if (drive / name).is_file()]
        owner = OUT / "OWNED_CHILD"
        receipt = helper.publish(base, label + "-physical", scope, [*source, remote, console, *extras,
                                  *([owner] if owner.is_file() else [])])
        closures.append(receipt)
        result = drive / "RESULT.json"
        if result.is_file():
            for path in (result, *(drive / (name + ".json") for name in AUDITS)):
                binder.bound_git(base, path, receipt)
                assert base.read(path)["passed"]
            selection[label].update(base.read(result))
        else:
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            selection[label].update(classification="technical_censor", failure=base.read(failure))
        selection[label]["release_id"] = base.read(receipt)["release_id"]
        if selection[label]["classification"] == "technical_censor":
            break
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"arms": selection, "new_formal_assignments": 0}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [once, ledger, remote, *closures])
    binder.bound_git(base, summary, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
