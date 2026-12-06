"""Execute the one qualified wait and revalidation from the archived DWA stop."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2610-vertical-causal-wait-physical"
PARENT = RUNS / "v2606_vertical_continuation_readback_recovery"
PARENT_TAG = "phase-v2606-vertical-continuation-readback-recovery-west-dwa-physical"
PARENT_DRIVE = PARENT / "west-dwa/drive"
SCREEN = RUNS / "v2609_vertical_geometry_timing_salvage"
SCREEN_TAG = "phase-v2609-vertical-geometry-timing-salvage-readout"
PRIOR_END = 15515
WAIT, MOVE, STOP = 1600, 800, 2200


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PARENT, SCREEN):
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
    screen_receipt = helper.receipt(SCREEN_TAG)
    screen, manifest = (SCREEN / name for name in ("drive/RESULT.json", "SOURCE_READBACK.json"))
    for path in (screen, manifest):
        binder.bound_git(base, path, screen_receipt)
    result = base.read(screen)
    selected = result["roots"]["DWA"]["selected"]
    assert selected["eligible"] and selected["wait_native"] == WAIT and selected["motion_native"] == MOVE
    assert not result["roots"]["RPP"]["eligible_count"]
    parent_receipt = helper.receipt(PARENT_TAG)
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources.extend((screen, manifest, parent_receipt, screen_receipt))
    sources.append(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
    inherited = base.read(manifest)["files"]
    reports = tuple(PARENT_DRIVE / (name + ".json") for name in (
        "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"))
    for path in reports:
        binder.bound_git(base, path, parent_receipt)
        assert base.read(path)["passed"]
    assert base.read(reports[0])["physical_steps"] == PRIOR_END
    sources.extend(reports)
    indexed = indexer.indexed_members(base, parent_receipt, token)
    for filename in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
                     "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz"):
        path = PARENT_DRIVE / "vehicle" / filename
        key = str(path.relative_to(ROOT))
        assert indexed[key] == inherited[key], key
    reset = RUNS / "v2549_vertical_full_stop_reference/horizontal_west_limit"
    reset_receipt = helper.receipt("phase-v2549-vertical-full-stop-reference-horizontal-west-limit-full-stop")
    for path in (reset / "TASK.json", reset / "PUBLIC_MAP.json"):
        binder.bound_git(base, path, reset_receipt)
        sources.append(path)
    sources.append(reset_receipt)
    for key, sha in inherited.items():
        assert binder.digest(record, ROOT / key) == sha, key
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = sorted(set(sources + [once]))
    freeze(base, record, sources, "Freeze the earliest certified DWA wait and physical revalidation", remote, inherited)
    flag, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert flag.read_text().startswith("V2332 alternate dynamic phase closed")
        flag.rename(held)
    try:
        console = helper.invoke(base, "west-dwa", "capture", 1500)
    finally:
        with base.locks():
            assert not flag.exists()
            held.rename(flag)
    extras = [OUT / "drive" / name for name in ("WAIT_DECISION.json", "SWITCH_DECISION.json",
              "SOURCE_MANIFEST.json", "CAUSAL_AUDIT.json") if (OUT / "drive" / name).is_file()]
    owner = OUT / "OWNED_CHILD"
    receipt = helper.publish(base, "physical", OUT, [*sources, remote, console, *extras, owner])
    drive = OUT / "drive"
    physical = drive / "RESULT.json"
    if physical.is_file():
        for path in (physical, *(drive / (name + ".json") for name in (
            "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"))):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        outcome = base.read(physical)
    else:
        failure = drive / "FAILURE.json"
        binder.bound_git(base, failure, receipt)
        outcome = {"classification": "technical_censor", "failure": base.read(failure)}
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"arms": {"west-dwa": outcome, "west-rpp": {
        "classification": "unexecuted", "reason": "no eligible forward salvage arc"}},
        "new_formal_assignments": 0}))
    closure = helper.publish(base, "summary", summary.parent.parent, [once, remote, receipt])
    binder.bound_git(base, summary, closure)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
