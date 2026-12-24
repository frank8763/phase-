"""Bind existing paired evidence before launching the two original-axis arms."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2596-vertical-axis-envelope-physical"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


saved = load(EXP / "v2595_vertical_causal_envelope_ablation/dispatch.py")
EAST, WEST, EPISODES = saved.EAST, saved.WEST, saved.EPISODES
STATIC, PARTITION, PRIOR, REFERENCE = saved.STATIC, saved.PARTITION, saved.PRIOR, saved.REFERENCE
LATER, LATEST, CONTRAST, SCREEN = saved.LATER, saved.LATEST, saved.CONTRAST, saved.SCREEN
OBSERVATION, ORACLE, PATH, CHECKPOINTS = saved.OBSERVATION, saved.ORACLE, saved.PATH, saved.CHECKPOINTS
KEY, PHASES, FLOOR, STOP, WAIT_SECONDS = saved.KEY, saved.PHASES, saved.FLOOR, saved.STOP, saved.WAIT_SECONDS
ROOT_NATIVE = 4315
BLOCK = 3400
REFUGES = {"east": RUNS / "v2591_vertical_east_extra_observation",
           "west": RUNS / "v2572_vertical_west_actual_upstream_refuge"}
ANCHOR = RUNS / "v2587_vertical_east_actual_upstream_refuge"
TRANSFER = RUNS / "v2580_vertical_reserved_route_dynamic_transfer"
WEST_SHORT = RUNS / "v2586_vertical_reserved_west_terminal_matched_short"
LONG_TAGS = {"east": "phase-v2593-vertical-reserved-east-commitment-pair-long-physical",
             "west": "phase-v2585-vertical-reserved-west-actual-terminal-extension-long-physical"}
STOPPED = {"east": 10915, "west": 6515}
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")


def scope_for(phase):
    return f"horizontal_{phase}_limit"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for scope in (saved.OUT, EAST, WEST, WEST_SHORT):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    sources = {HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")}
    sources.add(ROOT / "docs/PHASE_VERTICAL_RESERVED_MATCHED_PHASES_20261206.md")
    raw = {}

    def bind(tag, *paths):
        receipt = helper.receipt(tag)
        sources.add(receipt)
        for path in paths:
            binder.bound_git(base, path, receipt)
            sources.add(path)
        return receipt

    screen_result = saved.OUT / "drive/RESULT.json"
    screen_source = saved.OUT / "SOURCE_READBACK.json"
    bind(f"{saved.WAVE}-readout", screen_result, screen_source)
    assert base.read(screen_result)["passed"]
    old_sources = (screen_source, EAST / "SOURCE_READBACK.json", WEST_SHORT / "SOURCE_READBACK.json")
    bind(LONG_TAGS["east"], old_sources[1])
    bind("phase-v2586-vertical-reserved-west-terminal-matched-short-short-physical", old_sources[2])
    for report in old_sources:
        for file, digest in base.read(report)["files"].items():
            path = ROOT / file
            if path.suffix == ".py" and file.startswith("experiments/"):
                assert binder.digest(record, path) == digest
                sources.add(path)
            if any(path.is_relative_to(scope) for scope in (PRIOR, REFERENCE, SCREEN, *REFUGES.values())):
                if path.name in {"TASK.json", "PUBLIC_MAP.json", "RESULT.json", "REFERENCE_CERTIFICATES.jsonl",
                                 "REFUGE_CERTIFICATES.jsonl", "NATIVE_TRACE.npz", "SENSORS.json.gz",
                                 "CONTACTS.json.gz"}:
                    assert binder.digest(record, path) == digest
                    if "vehicle" in path.parts:
                        raw[file] = digest
                    else:
                        sources.add(path)
    sources.add(EXP / "v2595_vertical_causal_envelope_ablation/dispatch.py")
    for phase, (old, departure, controls) in EPISODES.items():
        proofs = tuple(old / (name + ".json") for name in ("RESULT", *AUDITS))
        receipt = bind(LONG_TAGS[phase], *proofs, *(old / name for name in (
            "APPROACH_CERTIFICATES.jsonl", "REFUGE_CERTIFICATES.jsonl", "SEGMENTS.jsonl")))
        assert all(base.read(path)["passed"] for path in proofs)
        assert base.read(proofs[0])["classification"] == "strict_arrival"
        indexed = indexer.indexed_members(base, receipt, token)
        for name in ("BODY_COMMANDS.json", "CONTACTS.json.gz", "INITIAL_STATE.npz",
                     "NATIVE_TRACE.npz", "SENSORS.json.gz", "SETUP.json"):
            path = old / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == indexed[relative], relative
            raw[relative] = indexed[relative]
        plan = controls / f"{departure}_modeled_reference_MODELED_PLAN.npz"
        relative = str(plan.relative_to(ROOT))
        digest = base.read(screen_source)["files"][relative]
        assert binder.digest(record, plan) == digest
        raw[relative] = digest
    build = STATIC / "BUILD.json"
    binary = ROOT / base.read(build)["binary_path"]
    assert binder.digest(record, binary) == base.read(build)["binary_sha256"]
    sources.update((build, binary))
    ordered = sorted(sources)
    remote = OUT / "SOURCE_READBACK.json"
    once = OUT / "QUEUE.once"
    freeze(base, record, ordered, "Freeze the two measured departures and original-axis physical ablation", remote, raw)
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")

    def invoke(phase, stage, seconds):
        gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            return helper.invoke(base, phase, stage, seconds)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)

    outcomes, closures = {}, []
    for phase in EPISODES:
        preflight_log = invoke(phase, "preflight", 240)
        preflight = OUT / phase / "preflight/RESULT.json"
        scope = OUT / phase
        log = None
        if preflight.is_file() and base.read(preflight)["passed"]:
            log = invoke(phase, "capture", 1500)
        else:
            (scope / "drive").mkdir(exist_ok=True)
            record.save(scope / "drive/FAILURE.json", record.transport.encoded(
                {"classification": "unexecuted", "stage": "saved_state_preflight"}))
        drive = scope / "drive"
        decision = [drive / name for name in (
            "APPROACH_CERTIFICATES.jsonl", "REFUGE_CERTIFICATES.jsonl", "DECISION.json", "CAUSAL_AUDIT.json",
            "SOURCE_MANIFEST.json") if (drive / name).is_file()]
        evidence = [*ordered, once, remote, preflight_log, OUT / "OWNED_CHILD", *decision]
        evidence.extend(path for path in (preflight, log) if path is not None and path.is_file())
        receipt = helper.publish(base, phase + "-physical", scope, evidence)
        closures.append(receipt)
        result = drive / "RESULT.json"
        if result.is_file():
            for path in (result, *(drive / (name + ".json") for name in AUDITS)):
                binder.bound_git(base, path, receipt)
                assert base.read(path)["passed"]
            outcomes[phase] = base.read(result)
        else:
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            error = base.read(failure)
            outcomes[phase] = {"classification": error.get("classification", "technical_censor"),
                               "physical_steps": error.get("physical_steps")}
        outcomes[phase]["release_id"] = base.read(receipt)["release_id"]
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"arms": outcomes, "new_formal_outcomes": 0}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [once, remote, *closures])
    binder.bound_git(base, summary, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
