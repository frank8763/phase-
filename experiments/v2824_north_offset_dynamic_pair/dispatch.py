"""Dispatch the ten bounded natural-root comparisons on Phase CPU2."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2824-north-offset-dynamic-pair"
STATIONARY = RUNS / "v2810_staggered_stationary_references"
REFERENCE = RUNS / "v2813_staggered_common_delay_references"
STATIC = RUNS / "v2814_staggered_static_four_methods"
ZERO = RUNS / "v2809_staggered_dynamic_zero"
MOVING = RUNS / "v2710_north_dynamic_moving_reference"
LAYOUT = "north_staggered_opening_negative_offset"
GRID = STATIC / LAYOUT / "grid"
PHASES = tuple(f"{LAYOUT}_{phase}_axis_limit" for phase in ("positive", "negative"))
ROOT_TICKS = dict.fromkeys(PHASES, 2200)
ANCHORS = {phase: STATIONARY / phase / "REFERENCE/drive" for phase in PHASES}
STRIP = (1.63, 2.27)
METHODS = ("RP-CCR", "RP-CCR-AXIS", "RPP", "DWA", "MPPI")
ARMS = {f"{key.removeprefix(LAYOUT + '_').removesuffix('_axis_limit')}-{method.lower()}": (key, method)
        for method in METHODS for key in PHASES}
AUDITS = ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")
ARM_SECONDS = 2400


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    prior = OUT / "PRECLAIM_FAILURE_01"
    launch = base.read(prior / "RESULT.json")
    assert not launch["once_claimed"] and launch["vehicle_steps"] == 0 and launch["exit"] == 2
    deadline = datetime.fromisoformat(launch["cutoff"])
    assert (deadline - datetime.now(timezone.utc)).total_seconds() > ARM_SECONDS + 180
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources += [prior / name for name in ("RESULT.json", "dispatch.console")]
    inherited = {}

    def bind(receipt, paths, raw=()):
        for name, digest in verify(base, indexer, token, receipt, paths, release_only=raw).items():
            assert inherited.setdefault(name, digest) == digest, name
        sources.extend((receipt, *(path for path in paths if path not in raw)))

    grid = GRID / "drive/PUBLIC_STATIC_GRID.json"
    upstream = (
        (STATIONARY, "phase-v2810-staggered-stationary-references-summary", []),
        (REFERENCE, "phase-v2813-staggered-common-delay-references-summary", []),
        (STATIC, "phase-v2814-staggered-static-four-methods-summary", [grid]),
        (RUNS / "v2748_north_offset_dynamic_paired_transfer", "phase-v2748-north-offset-dynamic-paired-transfer-summary", []),
    )
    for scope, tag, extra in upstream:
        source = scope / "SOURCE_READBACK.json"
        bind(helper.receipt(tag), [source, scope / "SUMMARY/drive/RESULT.json", *extra])
        for name, digest in base.read(source)["files"].items():
            assert inherited.setdefault(name, digest) == digest, name

    grid_data = base.read(grid)
    assert len(grid_data["data"]) == 57600
    assert grid_data["source_sha256"] == inherited[grid_data["source"]]
    public = base.read(ROOT / grid_data["source"])
    for phase in PHASES:
        label = phase.replace("_", "-")
        moving, resting = REFERENCE / phase / "drive", ANCHORS[phase]
        moving_reports = [moving / name for name in ("RESULT.json", *AUDITS)]
        bind(helper.receipt(f"phase-v2813-staggered-common-delay-references-{label}-physical"), moving_reports)
        assert all(base.read(path)["passed"] for path in moving_reports)
        assert base.read(moving_reports[0])["classification"] == "safety_refusal"
        tape = [resting / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz",
                "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz", "scene_model.mjb")]
        reports = [resting / name for name in ("RESULT.json", *AUDITS)]
        bind(helper.receipt(f"phase-v2810-staggered-stationary-references-{label}-full-stop"), reports + tape, tape)
        assert all(base.read(path)["passed"] for path in reports)
        assert base.read(reports[1])["replay_native"] == ROOT_TICKS[phase]
        assert base.read(tape[0])["known"] == base.read(ZERO / phase / "PUBLIC_MAP.json") == public
        assert base.read(ZERO / phase / "PUBLIC_STRIP.json") == {"lo_xy": [-5., STRIP[0]], "hi_xy": [5., STRIP[1]]}
        task = base.read(ZERO / phase / "TASK.json")
        assert task["actor"]["axis_xy"] == [1., 0.] and all(row[3] == 1. for row in task["signed_path"])
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name

    once, owner, plan, frozen = (OUT / name for name in ("QUEUE.once", "OWNED_CHILD", "ASSIGNMENTS.json", "SOURCE_READBACK.json"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    record.save(plan, record.transport.encoded({
        "layout": LAYOUT, "anchor": "natural_reset_2200", "arms": ARMS, "order": list(ARMS),
    }))
    sources.extend((once, plan))
    freeze(base, record, sources, "Freeze the staggered north dynamic four-method comparison and paired ablation",
           frozen, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {label: {"phase": phase, "method": method, "classification": "unexecuted"}
              for label, (phase, method) in ARMS.items()}
    publications = []
    for label, state in states.items():
        if (deadline - datetime.now(timezone.utc)).total_seconds() < ARM_SECONDS + 180:
            break
        with base.locks():
            assert "V2824" in gate.read_text() and not held.exists()
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", ARM_SECONDS)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        drive = scope / "drive"
        extras = [drive / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl",
                  "RECONSTRUCTED_DECISIONS.jsonl", "SOURCE_MANIFEST.json") if (drive / name).is_file()]
        receipt = helper.publish(base, label, scope, [once, plan, frozen, owner, console, *extras])
        publications.append(receipt)
        state["release_id"] = base.read(receipt)["release_id"]
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            verify(base, indexer, token, receipt, [failure])
            state.update(classification="technical_censor", failure=base.read(failure))
            break
        audits = [drive / name for name in AUDITS]
        verify(base, indexer, token, receipt, [result, *audits])
        assert all(base.read(path)["passed"] for path in audits)
        outcome = base.read(result)
        assert outcome["phase"] == state["phase"] and outcome["method"] == state["method"]
        assert outcome["stop_native"] == 2200
        state.update(outcome)
        if state["classification"] == "technical_censor":
            break

    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({
        "layout": LAYOUT, "anchor": "natural_reset_2200", "motion_block_cap": 2100,
        "four_method_assignments": 8, "additional_rpccr_ablation_assignments": 2,
        "new_formal_assignments": 0, "arms": states,
    }))
    receipt = helper.publish(base, "summary", summary.parent.parent, [*sources, frozen, owner, *publications])
    verify(base, indexer, token, receipt, [summary])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
