"""Launch the one bounded RPP dynamic feedback comparison."""
from datetime import datetime, timezone
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2511-a-held-noise-same-command-physical"
CASE = "visible_crossing_A"
ARMS = ("fixed",)
ROOTS = {}
ANCHOR = RUNS / "v2506_a_held_noise_seed_transfer"
PARENT = ANCHOR
EARLY = ANCHOR / "active"
WITNESS = RUNS / "v2510_a_held_noise_commitment_analysis"
PRIOR = WITNESS
PRIOR_UNIT = "phase-v2510-a-held-noise-commitment-analysis"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_limit = time.monotonic() + 2750
    while not (PRIOR / "QUEUE_EXIT").is_file():
        assert time.monotonic() < wait_limit
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", PRIOR_UNIT]).returncode == 0
        time.sleep(8)
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "0"
    deadline = time.monotonic() + 2320
    previous = WITNESS
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(previous)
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
            value["body"] = "A1 fixed forward control with five-step recertification and a full retained stop."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "continuation.py", "audit.py"))]

    def bind(file, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, file, receipt)
        source.extend((file, receipt))
        return base.read(file)

    screen = bind(previous / "drive/RESULT.json", PRIOR_UNIT + "-readout")
    observed = screen["source_physical_outcomes"]["active"]
    proposal = screen["histories"].get("active")
    if observed["classification"] != "arrival" or not proposal or not proposal["eligible_for_live_short_comparison"]:
        summary = OUT / "SUMMARY"
        (summary / "drive").mkdir(parents=True)
        record.save(summary / "drive/RESULT.json", record.transport.encoded({
            "same_command_short": {"classification": "unexecuted", "physical_native": 0,
                                   "reason": "active_history_did_not_meet_prospective_admission"},
            "active_qualification": observed, "new_formal_tasks": 0,
        }))
        helper.publish(base, "summary", summary, source)
        return
    assert observed["used_finish_native"] in (3750, 4000)
    assert proposal["first_short_refusal"]["native"] > observed["used_finish_native"]
    archive_tag = "phase-v2506-a-held-noise-seed-transfer-active-physical"
    comparator = bind(EARLY / CASE / "NAVIGATE/drive/RESULT.json", archive_tag)
    assert comparator["development_pose_arrival"] and comparator["stop_native"] == 2200
    early_path = OUT / "active"
    early_path.mkdir()
    for name in ("REGISTERED_CERTIFICATES.json", "PREFLIGHT.json", "CANDIDATE_TASKS.json"):
        path = EARLY / name
        bind(path, archive_tag)
        target = (early_path if name == "REGISTERED_CERTIFICATES.json" else OUT) / name
        record.save(target, path.read_bytes())
        source.append(target)
    measurement = helper.receipt("phase-v2506-a-held-noise-seed-transfer-measurement")
    source.append(measurement)
    static_source = RUNS / "v2411_static_tracking_reserve_trial/SOURCE_READBACK.json"
    preserved = bind(static_source, "phase-v2411-static-tracking-reserve-north-south-full-pose-certificate")
    inherited = dict(preserved["files"])
    assert all(binder.digest(record, ROOT / key) == value for key, value in inherited.items())
    schemas = [EXP / name for name in (
        "v2469_dynamic_native_proposal_binding/run.py", "v2464_a_delayed_heading_matching/run.py",
        "v2439_a_causal_paired_navigation/run.py", "v2437_a_causal_full_ray_history/screen.py",
        "v2421_a_active_view_capture/audit.py", "v2352_online_entry_trace_validation/screen.py",
        "v2281_strong_common_comparison/independent_audit.py",
    )]
    source.extend(schemas)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    footprints = [
        (measurement, ANCHOR / CASE / "REFERENCE/drive/vehicle",
         ("SETUP.json", "SENSORS.json.gz", "INITIAL_STATE.npz", "scene_model.mjb")),
        (helper.receipt(archive_tag), EARLY / CASE / "NAVIGATE/drive/vehicle",
         ("SETUP.json", "SENSORS.json.gz", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "CONTACTS.json.gz")),
    ]
    for receipt, root, names in footprints:
        index = indexer.indexed_members(base, receipt, token)
        for name in names:
            path = root / name
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[relative]
            inherited[relative] = index[relative]
    frozen = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the held-seed A1 same-command five-step arm", frozen, inherited)
    admission = OUT / "ADMISSION_READBACK.json"
    record.save(admission, frozen.read_bytes())
    outcome = {"classification": "unexecuted", "physical_native": 0}
    scope = OUT / CASE / "NAVIGATE"

    def invoke(base, arm, stage, seconds):
        assert stage == "capture" and seconds == 720
        return helper.invoke(base, arm, stage, 900)

    def publish(base, label, path, files):
        journal = path / "drive/FIXED_DECISIONS.jsonl"
        return helper.publish(base, label, path, [*files, *([journal] if journal.is_file() else [])])

    operation = SimpleNamespace(invoke=invoke, publish=publish)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        physical = transfer.arm_result(base, binder, operation, scope, "fixed",
                                       [*source, frozen, admission], outcome, deadline)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        if outcome.get("termination") == "FIXED_COMMON_FEEDBACK_HORIZON" and outcome["classification"] == "safety_refusal":
            outcome["classification"] = "safe_horizon"
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(outcome))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "same_command_short": outcome, "matched_early_comparator": comparator, "new_formal_tasks": 0,
    }))
    owner = OUT / "OWNED_CHILD"
    helper.publish(base, "summary", summary, [*source, OUT / "ASSIGNMENTS.json",
                   *([owner] if owner.is_file() else []), *([physical] if physical else [])])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
