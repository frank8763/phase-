"""Bind the existing route, physical tapes, and original native solver sources."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2598-vertical-equal-native-proposal"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


screen = load(EXP / "v2595_vertical_causal_envelope_ablation/dispatch.py")
EPISODES, STATIC = screen.EPISODES, screen.STATIC
PARTITION, PRIOR, REFERENCE, LATER = screen.PARTITION, screen.PRIOR, screen.REFERENCE, screen.LATER
LATEST, CONTRAST, SCREEN, OBSERVATION = screen.LATEST, screen.CONTRAST, screen.SCREEN, screen.OBSERVATION
ORACLE, PATH, CHECKPOINTS = screen.ORACLE, screen.PATH, screen.CHECKPOINTS
KEY, PHASES, FLOOR, STOP, WAIT_SECONDS = screen.KEY, screen.PHASES, screen.FLOOR, screen.STOP, screen.WAIT_SECONDS
ROUTE = RUNS / "v2580_vertical_reserved_route_dynamic_transfer"
PREVIOUS = RUNS / "v2469_dynamic_native_proposal_binding"
# The archived native solver helper imports these for its original entry point.
CASE, PARENT, ROOTS = "vertical_offset_corridor", ROUTE, EPISODES
LONG_TAGS = {"east": "phase-v2593-vertical-reserved-east-commitment-pair-long-physical",
             "west": "phase-v2585-vertical-reserved-west-actual-terminal-extension-long-physical"}
DURATIONS = (5, 1600, 2100, 2600, 3400)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    physical = RUNS / "v2596_vertical_axis_envelope_physical"
    for scope in (screen.OUT, physical, ROUTE, PREVIOUS):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    paper = RUNS / "v2597_vertical_axis_envelope_paper_readout"
    assert (paper / "QUEUE.once").is_file() and (paper / "QUEUE_EXIT").read_text().strip() == "0"
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = {HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")}
    inherited = {}

    def bind(tag, *files):
        receipt = helper.receipt(tag)
        for path in files:
            binder.bound_git(base, path, receipt)
        sources.update((receipt, *files))
        return receipt

    previous_source = PREVIOUS / "SOURCE_READBACK.json"
    helper_source = EXP / "v2469_dynamic_native_proposal_binding/run.py"
    bind("phase-v2469-dynamic-native-proposal-binding-readout", previous_source, helper_source)
    previous = base.read(previous_source)["files"]
    for name, sha in previous.items():
        if name.startswith(("experiments/", "runtime/")) or Path(name).suffix in (".so", ".cpp"):
            inherited[name] = sha
    for relative in ("runs/v1675_dwa_reference_intake/upstream/PathPlanning/DynamicWindowApproach/dynamic_window_approach.py",
                     "runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json"):
        inherited[relative] = previous[relative]
    original = screen.OUT / "SOURCE_READBACK.json"
    bind(f"{screen.WAVE}-readout", original, screen.OUT / "drive/RESULT.json")
    inherited.update(base.read(original)["files"])
    sources.add(EXP / "v2595_vertical_causal_envelope_ablation/dispatch.py")
    bind("phase-v2596-vertical-axis-envelope-physical-summary", physical / "SUMMARY/drive/RESULT.json")
    bind("phase-v2597-vertical-axis-envelope-paper-readout-readout", paper / "drive/RESULT.json")
    tasks = {}
    for phase, (drive, departure, controls) in EPISODES.items():
        name = f"horizontal_{phase}_limit"
        task_path = ROUTE / name / "TASK.json"
        bind(f"phase-v2580-vertical-reserved-route-dynamic-transfer-horizontal-{phase}-limit", task_path)
        tasks[phase] = base.read(task_path)
        assert tasks[phase]["stop_native"] == STOP
        proofs = tuple(drive / (label + ".json") for label in (
            "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT", "CAUSAL_AUDIT"))
        receipt = bind(LONG_TAGS[phase], *proofs, drive / "SEGMENTS.jsonl")
        assert all(base.read(report)["passed"] for report in proofs)
        assert base.read(proofs[0])["matched_late_prefix_native"] == departure
        indexed = indexer.indexed_members(base, receipt, token)
        for label in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "BODY_COMMANDS.json"):
            path = drive / "vehicle" / label
            relative = str(path.relative_to(ROOT))
            assert inherited[relative] == indexed[relative], relative
        assert str((controls / f"{departure}_modeled_reference_MODELED_PLAN.npz").relative_to(ROOT)) in inherited
    assert tasks["east"]["path"] == tasks["west"]["path"]
    assert tasks["east"]["goal_xy"] == tasks["west"]["goal_xy"]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.add(once)
    source_files = sorted(sources)
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, source_files, "Freeze equal native proposal inputs on the reserved dynamic route", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "registered", "screen", 720)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    drive = OUT / "drive"
    partial = [path for path in (drive / "east.jsonl", drive / "west.jsonl") if path.is_file()]
    owner = OUT / "OWNED_CHILD"
    extra = [*source_files, remote, console, *partial]
    if owner.is_file():
        extra.append(owner)
    closure = helper.publish(base, "readout", OUT, extra)
    result = drive / "RESULT.json"
    binder.bound_git(base, result, closure)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
