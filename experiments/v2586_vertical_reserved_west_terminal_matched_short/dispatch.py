"""Freeze the archived long result and the matching short schedule with the same terminal rule."""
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
WAVE = "phase-v2586-vertical-reserved-west-terminal-matched-short"
LONG = RUNS / "v2585_vertical_reserved_west_actual_terminal_extension"
ANCHOR = RUNS / "v2582_vertical_reserved_west_wide_commitment"
TERMINAL_SCREEN = RUNS / "v2584_vertical_reserved_west_terminal_extension"
FINAL = 16573
PAIR = RUNS / "v2576_vertical_west_wider_commitment"
PARTITION = RUNS / "v2581_vertical_reserved_west_control_qualification"
WEST = RUNS / "v2572_vertical_west_actual_upstream_refuge"
PRIOR = RUNS / "v2549_vertical_full_stop_reference"
REFERENCE = RUNS / "v2551_vertical_common_full_stop_departure"
STATIC = RUNS / "v2519_heldout_layout_extension_four_methods"
SCREEN = RUNS / "v2570_vertical_upstream_refuge_readback"
KEY = "horizontal_west_limit"
ARMS = ("short",)
ROOT_NATIVE, BOUND = 4315, 6915

# Names imported by the frozen reference, control and commitment routines.
LATER = RUNS / "v2560_vertical_causal_refusal_recovery"
LATEST = RUNS / "v2573_vertical_west_refuge_departure_geometry"
CONTRAST = RUNS / "v2558_vertical_restart_refusal_contrast"
OBSERVATION = REFERENCE
ORACLE = RUNS / "v2546_vertical_phase_departure_windows/drive/RESULT.json"
PATH = STATIC / "vertical_offset_corridor/REFERENCE/drive"
CHECKPOINTS = ()
PHASES = ("horizontal_east_limit", KEY)
FLOOR, STOP, WAIT_SECONDS = .24353421020226934, 2200, 97


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    deadline = time.monotonic() + 420
    while not (LONG / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline, "V2585 is still open at the comparator launch deadline"
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2585-vertical-reserved-west-actual-terminal-extension.service"]).returncode == 0
        time.sleep(10)
    for scope in (PRIOR, REFERENCE, SCREEN, WEST, LATEST, PARTITION, PAIR, ANCHOR, TERMINAL_SCREEN, LONG):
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
    sources.append(ROOT / "docs/PHASE_VERTICAL_RESERVED_ROUTE_TRANSFER_20261206.md")
    sources.extend(EXP / name for name in (
        "v2522_heldout_dynamic_zero_admission/run.py", "v2551_vertical_common_full_stop_departure/run.py",
        "v2551_vertical_common_full_stop_departure/audit.py", "v2572_vertical_west_actual_upstream_refuge/run.py",
        "v2567_vertical_east_committed_suffix/run.py", "v2565_vertical_suffix_control_qualification/run.py",
        "v2352_online_entry_trace_validation/screen.py", "v2385_shifted_certificates_attribution/screen.py",
        "v2564_vertical_stopped_suffix_windows/run.py", "v2561_vertical_causal_departure_windows/run.py",
        "v2361_crossing_periodic_constraint_tube/tube.py", "v2575_vertical_west_refuge_commitment_pair/audit.py",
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

    paired = LONG / "SUMMARY/drive/RESULT.json"
    bind("phase-v2585-vertical-reserved-west-actual-terminal-extension-summary", (paired,))
    verified = base.read(paired)["arms"]["long"]
    assert verified["classification"] == "strict_arrival" and verified["passed"]
    assert verified["terminal_extension_native"] == 180 and verified["terminal_extension_stop_native"] == STOP
    live = LONG / "long/drive"
    audits = tuple(live / (name + ".json") for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"))
    bind("phase-v2585-vertical-reserved-west-actual-terminal-extension-long-physical", audits)
    assert all(base.read(path)["passed"] for path in audits)
    terminal = TERMINAL_SCREEN / "drive/RESULT.json"
    bind("phase-v2584-vertical-reserved-west-terminal-extension-readout", (terminal,))
    new = base.read(terminal)
    assert new["passed"] and new["physical_root_native"] == FINAL and new["actor_coverage_gap_m"] == 0.
    assert new["selected"]["moving_native"] == 180 and new["selected"]["request"] == [.06, 0.]
    followed = ANCHOR / "SUMMARY/drive/RESULT.json"
    bind("phase-v2582-vertical-reserved-west-wide-commitment-summary", (followed,))
    prior = base.read(followed)["arms"]["long"]
    assert prior["classification"] == "other_nonarrival" and prior["physical_steps"] == FINAL
    actual = ANCHOR / "long/drive"
    contents = ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json")
    bind("phase-v2582-vertical-reserved-west-wide-commitment-long-physical",
         tuple(actual / name for name in (*contents, "APPROACH_CERTIFICATES.jsonl", "REFUGE_CERTIFICATES.jsonl", "SEGMENTS.jsonl")),
         tuple(actual / "vehicle" / name for name in (
             "SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "CONTACTS.json.gz")))
    assert all(base.read(actual / name)["passed"] for name in contents)
    pair_summary = PAIR / "SUMMARY/drive/RESULT.json"
    bind("phase-v2576-vertical-west-wider-commitment-summary", (pair_summary,))
    old = base.read(pair_summary)["arms"]["long"]
    assert old["classification"] == "safety_refusal" and old["status"] == "NEW_BRAKE_REFUSED"
    assert old["additional_moving_native"] == 3400 and old["stop_native"] == STOP
    qualify = PARTITION / "drive/RESULT.json"
    plan = PARTITION / f"drive/{BOUND}_modeled_reference_MODELED_PLAN.npz"
    bind("phase-v2581-vertical-reserved-west-control-qualification-readout", (qualify,), (plan,))
    options = base.read(qualify)["roots"]
    preferred = next(row for row in options if row["modes"].get("modeled_reference", {}).get("eligible_for_real_followup"))
    assert preferred["actual_stopped_native"] == BOUND and preferred["actor_coverage_gap_m"] == 0
    partition, = [row for row in preferred["modes"]["modeled_reference"]["reserve_aware_duration_cap_results"]
                  if row["cap_native"] == 3400]
    assert partition["qualified"] and partition["knots_native"] == [0, 3400, 6800, 7458]
    bind("phase-v2570-vertical-upstream-refuge-readback-readout", (SCREEN / "drive/RESULT.json",))
    stored = ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "CONTACTS.json.gz")
    wait = PRIOR / KEY / "REFERENCE/drive"
    bind("phase-v2549-vertical-full-stop-reference-horizontal-west-limit-full-stop",
         (PRIOR / KEY / "TASK.json", PRIOR / KEY / "PUBLIC_MAP.json", wait / "RESULT.json"),
         tuple(wait / "vehicle" / name for name in stored if name != "CONTACTS.json.gz"))
    earlier = REFERENCE / KEY / "drive"
    bind("phase-v2551-vertical-common-full-stop-departure-horizontal-west-limit",
         (earlier / "RESULT.json", earlier / "REFERENCE_CERTIFICATES.jsonl"),
         tuple(earlier / "vehicle" / name for name in stored))
    west = WEST / KEY / "drive"
    bind("phase-v2572-vertical-west-actual-upstream-refuge-west-refuge",
         tuple(west / name for name in ("RESULT.json", "REPLAY.json", "CAUSAL_AUDIT.json",
                                        "INDEPENDENT_AUDIT.json", "REFUGE_CERTIFICATES.jsonl")),
         tuple(west / "vehicle" / name for name in stored))
    build = STATIC / "BUILD.json"
    binary = ROOT / base.read(build)["binary_path"]
    assert binder.digest(record, binary) == base.read(build)["binary_sha256"]
    sources.extend((build, binary))
    assert all(file.is_file() for file in sources)
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze the same reserved west start and terminal rule for the five-step comparator", remote, raw)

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
        extra = [drive / name for name in ("APPROACH_CERTIFICATES.jsonl", "REFUGE_CERTIFICATES.jsonl", "SEGMENTS.jsonl",
                                           "CAUSAL_AUDIT.json", "NATIVE_RESERVES.json", "TERMINAL_EXTENSION.json") if (drive / name).is_file()]
        receipt = helper.publish(base, arm + "-physical", scope, [*sources, remote, console, *extra,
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
    record.save(summary, record.transport.encoded({"phase": KEY, "departure_native": BOUND, "arms": outcomes,
                                                   "new_formal_outcomes": 0}))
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
