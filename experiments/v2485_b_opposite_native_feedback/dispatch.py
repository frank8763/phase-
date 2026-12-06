"""Run admitted B-crossing native-feedback arms once, with original audits."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2485-b-opposite-native-feedback"
CASE = "visible_crossing_B"
SITE = "plus30"
ARMS = ("rpp", "dwa", "mppi")
ROOTS = {}
PARENT = RUNS / "v2407_joint_crossing_pairs"
REFERENCE = RUNS / "v2406_joint_crossing_references"
REGISTERED = PARENT / SITE
DENSE = REGISTERED / CASE / "DENSE/drive"
QUALIFIER = RUNS / "v2484_b_opposite_native_entry"
QUALIFIER_WAVE = "phase-v2484-b-opposite-native-entry"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def run_arm(base, helper, binder, arm, scope, source):
    drive = scope / "drive"
    console = helper.invoke(base, arm, "capture", 900)
    named = ("TRAJECTORY_AUDIT.json", "PAIR_ENTRY_AUDIT.json", "NATIVE_DECISIONS.jsonl",
             "FEEDBACK_SPANS.jsonl", "LONG_CERTIFICATE.json")
    receipt = helper.publish(base, arm + "-physical", scope,
                             [*source, console, *(drive / name for name in named if (drive / name).is_file())])
    result = drive / "RESULT.json"
    release = base.read(receipt)["release_id"]
    if not result.is_file():
        failure = base.read(drive / "FAILURE.json")
        counts = drive / "CAPABILITY_SUMMARY.json"
        if counts.is_file():
            binder.bound_git(base, counts, receipt)
        actual_count = failure.get("actual_native")
        if actual_count is None and counts.is_file():
            actual_count = base.read(counts)["actual_native"]
        return {"classification": "technical_censor", "actual_native": actual_count,
                "reason": failure.get("error", str(failure)), "release_id": release}, receipt
    binder.bound_git(base, result, receipt)
    actual = base.read(result)
    assert actual["stop_native"] == 2200 and actual["full_stop_complete"] and actual["bad_contacts"] == 0
    for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json", "PAIR_ENTRY_AUDIT.json"):
        check = drive / name
        binder.bound_git(base, check, receipt)
        assert base.read(check)["passed"]
    prefix = base.read(drive / "PAIR_ENTRY_AUDIT.json")["same_measured_prefix_native"]
    states = [json.loads(row) for row in (drive / "NATIVE_DECISIONS.jsonl").read_text().splitlines()]
    termination = states[-1]
    if termination["technical"] is not None:
        label = "technical_censor"
    elif actual["development_pose_arrival"]:
        label = "arrival"
    elif actual["termination"] == "B_NATIVE_COMMON_HORIZON":
        label = "safe_horizon"
    else:
        label = "safety_refusal"
    updates = [row for row in states if row["type"] == "REFRESH"]
    return {"classification": label, "actual_native": actual["actual_native"], "release_id": release,
            "causal_updates": updates,
            "normal_native": actual["normal_native"], "same_measured_prefix_native": prefix,
            "terminal_distance_m": actual["goal_distance_m"], "minimum_actual_clearance_m": actual["minimum_actual_clearance_m"],
            "bad_contacts": actual["bad_contacts"], "end": actual["termination"],
            "reason": termination["native_detail"]}, receipt


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 3500
    until = time.monotonic() + 600
    while not (QUALIFIER / "QUEUE_EXIT").is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", QUALIFIER_WAVE]).returncode == 0
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(QUALIFIER)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "One online forecast refresh with original B control, cadence, braking and safety gates."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py"))]

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path)

    checked = bind(QUALIFIER / "drive/RESULT.json", QUALIFIER_WAVE + "-readout")
    assert checked["passed"] and checked["causal_root_native"] == 3875
    static = bind(RUNS / "v2411_static_tracking_reserve_trial/SOURCE_READBACK.json",
                  "phase-v2411-static-tracking-reserve-north-south-full-pose-certificate")
    inherited = dict(static["files"])
    dense_tag = "phase-v2407-joint-crossing-pairs-plus30-dense"
    archive = bind(DENSE / "RESULT.json", dense_tag)
    assert archive["development_pose_arrival"] and archive["stop_native"] == 2200
    package = OUT / SITE
    package.mkdir()
    for name in ("CANDIDATE_TASKS.json", "PREFLIGHT.json", "ACTUAL_REFERENCE_INPUTS.json"):
        target = package / name
        bind(REGISTERED / name, dense_tag)
        record.save(target, (REGISTERED / name).read_bytes())
        source.append(target)
    anchor = DENSE / "LONG_CERTIFICATE.json"
    assert bind(anchor, dense_tag) == checked["archived_long"]
    expected = package / "EXPECTED_CAUSAL_ROOT.json"
    record.save(expected, anchor.read_bytes())
    source.append(expected)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    historical = helper.receipt("phase-v2406-joint-crossing-references-plus30-reference")
    source.append(historical)
    index_ref = indexer.indexed_members(base, historical, token)
    for key, expected_sha in base.read(package / "ACTUAL_REFERENCE_INPUTS.json").items():
        assert index_ref[key] == expected_sha
        inherited[key] = expected_sha
    index = indexer.indexed_members(base, helper.receipt(dense_tag), token)
    for name in ("SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz"):
        path = DENSE / "vehicle" / name
        relative = str(path.relative_to(ROOT))
        inherited[relative] = index[relative]
    assert all(binder.digest(record, ROOT / key) == val for key, val in inherited.items())
    source.extend(EXP / name for name in (
        "v2390_dense_causal_prospective/run.py", "v2382_shifted_crossing_pairs/run.py",
        "v2351_online_causal_refuge/run.py", "v2469_dynamic_native_proposal_binding/run.py",
        "v2352_online_entry_trace_validation/screen.py", "v2361_crossing_periodic_constraint_tube/tube.py",
        "v2385_shifted_certificates_attribution/screen.py",
    ))
    source.extend([EXP / "v2478_b_native_feedback_audit_closure/prefix_audit.py",
                   EXP / "v2475_b_native_feedback_live/run.py"])
    registered = OUT / "REGISTERED_METHODS.json"
    record.save(registered, record.transport.encoded({
        "order": list(ARMS), "method_count": len(ARMS), "common_hold": checked["full_stop"]["common_safety_prediction_pass"],
        "entry_method_check": {arm: checked["native_queries"][arm].get("five_step_common_gate", {}).get(
            "common_safety_prediction_pass", False) for arm in ARMS},
    }))
    source.append(registered)
    frozen = package / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze one online causal forecast update for B native feedback", frozen, inherited)
    admission = package / "ADMISSION_READBACK.json"
    record.save(admission, frozen.read_bytes())
    ready, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    outcomes = {arm: {"classification": "unexecuted", "actual_native": 0,
                      "reason": "not_started"} for arm in ARMS}
    receipts = []
    with base.locks():
        assert ready.read_text().startswith("V2332 alternate dynamic phase closed")
        ready.rename(saved)
    try:
        qualification = base.read(registered)
        for arm in ARMS:
            if not qualification["common_hold"] or not qualification["entry_method_check"][arm]:
                outcomes[arm] = {"classification": "unexecuted", "actual_native": 0,
                                 "reason": "shared_hold_or_native_first_action_refused"}
                continue
            if time.monotonic() + 1000 >= deadline:
                outcomes[arm] = {"classification": "unexecuted", "actual_native": 0, "reason": "bounded_window"}
                continue
            outcomes[arm] = {"classification": "technical_censor", "actual_native": None,
                             "reason": "started_without_verified_terminal_classification"}
            outcomes[arm], receipt = run_arm(base, helper, binder, arm, package / CASE / arm,
                                             [*source, frozen, admission])
            current = package / CASE / arm / "ASSIGNMENT.json"
            record.save(current, record.transport.encoded(outcomes[arm]))
            receipts.extend((receipt, current))
    finally:
        with base.locks():
            assert not ready.exists()
            saved.rename(ready)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(outcomes))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "condition": SITE, "native_arms": outcomes, "archived_long_comparator": archive, "new_formal_tasks": 0,
    }))
    owner = OUT / "OWNED_CHILD"
    helper.publish(base, "summary", summary, [*source, OUT / "ASSIGNMENTS.json",
                   *([owner] if owner.is_file() else []), *receipts])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
