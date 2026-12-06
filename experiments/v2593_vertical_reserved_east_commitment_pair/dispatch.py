"""Freeze one eligible measured east departure before dispatching both schedules."""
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
WAVE = "phase-v2593-vertical-reserved-east-commitment-pair"
PARTITION = RUNS / "v2592_vertical_reserved_east_later_control_qualification"
REFUGE = RUNS / "v2591_vertical_east_extra_observation"
ANCHOR = RUNS / "v2587_vertical_east_actual_upstream_refuge"
TRANSFER = RUNS / "v2580_vertical_reserved_route_dynamic_transfer"
PRIOR = RUNS / "v2549_vertical_full_stop_reference"
REFERENCE = RUNS / "v2551_vertical_common_full_stop_departure"
STATIC = RUNS / "v2519_heldout_layout_extension_four_methods"
SCREEN = RUNS / "v2570_vertical_upstream_refuge_readback"
LATER = RUNS / "v2560_vertical_causal_refusal_recovery"
LATEST = RUNS / "v2590_vertical_reserved_east_departure_windows"
CONTRAST = RUNS / "v2558_vertical_restart_refusal_contrast"
OBSERVATION = REFERENCE
ORACLE = RUNS / "v2546_vertical_phase_departure_windows/drive/RESULT.json"
PATH = STATIC / "vertical_offset_corridor/REFERENCE/drive"
CHECKPOINTS = ()
KEY, PHASES = "horizontal_east_limit", ("horizontal_east_limit", "horizontal_west_limit")
ARMS = ("long", "short")
ROOT_NATIVE, OBSERVED = 4315, 10915
FLOOR, STOP, WAIT_SECONDS = .24353421020226934, 2200, 97


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    until = time.monotonic() + 300
    while not (PARTITION / "QUEUE_EXIT").is_file():
        assert time.monotonic() < until, "V2592 has not finished the readback by the launch deadline"
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2592-vertical-reserved-east-later-control-qualification.service"]).returncode == 0
        time.sleep(8)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PRIOR, REFERENCE, SCREEN, REFUGE, PARTITION):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources.extend(EXP / name for name in (
        "v2591_vertical_east_extra_observation/run.py", "v2551_vertical_common_full_stop_departure/run.py",
        "v2551_vertical_common_full_stop_departure/audit.py", "v2522_heldout_dynamic_zero_admission/run.py",
        "v2567_vertical_east_committed_suffix/run.py", "v2565_vertical_suffix_control_qualification/run.py",
        "v2352_online_entry_trace_validation/screen.py", "v2385_shifted_certificates_attribution/screen.py",
        "v2564_vertical_stopped_suffix_windows/run.py", "v2561_vertical_causal_departure_windows/run.py",
        "v2361_crossing_periodic_constraint_tube/tube.py",
    ))
    raw = {}

    def bind(tag, papers, records=()):
        receipt = helper.receipt(tag)
        sources.append(receipt)
        for path in papers:
            binder.bound_git(base, path, receipt)
            sources.append(path)
        if records:
            members = indexer.indexed_members(base, receipt, token)
            for path in records:
                relative = str(path.relative_to(ROOT))
                assert binder.digest(record, path) == members[relative], relative
                raw[relative] = members[relative]

    qualification = PARTITION / "drive/RESULT.json"
    roots = base.read(qualification)["roots"]
    selection = None
    for root in roots:
        mode = root["modes"].get("modeled_reference", {})
        wide = next((row for row in mode.get("reserve_aware_duration_cap_results", ())
                     if row["cap_native"] == 3400 and row["qualified"]), None)
        if mode.get("eligible_for_real_followup") and wide is not None:
            assert root["actor_coverage_gap_m"] == 0.
            selection = {"actual_stopped_native": root["actual_stopped_native"], "knots_native": wide["knots_native"],
                         "plan_sha256": mode["plan_sha256"], "mode": "modeled_reference", "cap_native": 3400}
            break
    assert selection is not None, "No registered east root qualified for the equal-cap pair"
    plan = PARTITION / f"drive/{selection['actual_stopped_native']}_modeled_reference_MODELED_PLAN.npz"
    bind("phase-v2592-vertical-reserved-east-later-control-qualification-readout", (qualification,), (plan,))
    assert selection["plan_sha256"] == binder.digest(record, plan)
    bind("phase-v2570-vertical-upstream-refuge-readback-readout", (SCREEN / "drive/RESULT.json",))
    stored = ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "CONTACTS.json.gz")
    wait = PRIOR / KEY / "REFERENCE/drive"
    bind("phase-v2549-vertical-full-stop-reference-horizontal-east-limit-full-stop",
         (PRIOR / KEY / "TASK.json", PRIOR / KEY / "PUBLIC_MAP.json", wait / "RESULT.json"),
         tuple(wait / "vehicle" / name for name in stored if name != "CONTACTS.json.gz"))
    earlier = REFERENCE / KEY / "drive"
    bind("phase-v2551-vertical-common-full-stop-departure-horizontal-east-limit",
         (earlier / "RESULT.json", earlier / "REFERENCE_CERTIFICATES.jsonl"),
         tuple(earlier / "vehicle" / name for name in stored))
    refuge = REFUGE / KEY / "drive"
    bind("phase-v2591-vertical-east-extra-observation-east-observation",
         tuple(refuge / name for name in ("RESULT.json", "REPLAY.json", "CAUSAL_AUDIT.json",
                                         "INDEPENDENT_AUDIT.json", "REFUGE_CERTIFICATES.jsonl")),
         tuple(refuge / "vehicle" / name for name in (*stored, "BODY_COMMANDS.json")))
    assert base.read(refuge / "RESULT.json")["actual_native"] == 13115
    build = STATIC / "BUILD.json"
    binary = ROOT / base.read(build)["binary_path"]
    assert binder.digest(record, binary) == base.read(build)["binary_sha256"]
    sources.extend((build, binary))
    assert all(file.is_file() for file in sources)
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    chosen = OUT / "SELECTION.json"
    record.save(chosen, record.transport.encoded(selection))
    sources.extend((once, chosen))
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze one measured east departure and both commitments on the reserved route", remote, raw)

    outcomes, closures = {}, []
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    for arm in ARMS:
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(saved)
        try:
            console = helper.invoke(base, arm, "capture", 1500)
        finally:
            with base.locks():
                assert not gate.exists()
                saved.rename(gate)
        scope, owner = OUT / arm, OUT / "OWNED_CHILD"
        drive = scope / "drive"
        extras = [drive / name for name in ("APPROACH_CERTIFICATES.jsonl", "REFUGE_CERTIFICATES.jsonl", "SEGMENTS.jsonl",
                                            "CAUSAL_AUDIT.json", "NATIVE_RESERVES.json", "TERMINAL_EXTENSION.json")
                  if (drive / name).is_file()]
        receipt = helper.publish(base, arm + "-physical", scope, [*sources, remote, console, *extras,
                                                                  *([owner] if owner.is_file() else [])])
        closures.append(receipt)
        result = drive / "RESULT.json"
        if result.is_file():
            for proof in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"):
                path = drive / (proof + ".json")
                binder.bound_git(base, path, receipt)
                assert base.read(path)["passed"]
            outcomes[arm] = base.read(result)
        else:
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            outcomes[arm] = {"classification": "technical_censor", "physical_steps": base.read(failure).get("physical_steps")}
        outcomes[arm]["release_id"] = base.read(receipt)["release_id"]
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"phase": KEY, "departure_native": selection["actual_stopped_native"],
                                                   "arms": outcomes, "new_formal_outcomes": 0}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [once, chosen, remote, *closures])
    binder.bound_git(base, summary, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
