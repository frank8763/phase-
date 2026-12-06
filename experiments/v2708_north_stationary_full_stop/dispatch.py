"""Bind and run the two previously qualified north stationary references."""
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
PRIOR = RUNS / "v2706_north_dynamic_native_zero"
RECOVERY = RUNS / "v2707_north_zero_archive_recovery"
STATIC = RUNS / "v2326_global_static_bound_allocator"
WAVE = "phase-v2708-north-stationary-full-stop"
PRIOR_WAVE = "phase-v2706-north-dynamic-native-zero"
RECOVERY_WAVE = "phase-v2707-north-zero-archive-recovery"
KEYS = ("horizontal_east_limit", "horizontal_west_limit")
STOP, STRIP = 2200, (1.00, 1.64)
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    indexer = helper.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    prior = load(EXP / RECOVERY.name / "dispatch.py")
    record = base.record

    def retry_blob_read(route, *, value=None):
        for attempt in range(3):
            try:
                return original_api(route, value=value)
            except subprocess.TimeoutExpired:
                if value is not None or "/git/blobs/" not in route or attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))

    original_api = base.transport_api
    base.transport_api = record.transport.api = retry_blob_read
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    prior.prior_closed()
    assert (RECOVERY / "QUEUE_EXIT").read_text().strip() == "0"
    assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           RECOVERY_WAVE + "-absolute"]).returncode != 0
    recovery_result = RECOVERY / "SUMMARY/drive/RESULT.json"
    recovery_receipt = helper.receipt(RECOVERY_WAVE + "-summary")
    binder.bound_git(base, recovery_result, recovery_receipt)
    conditions = base.read(recovery_result)["conditions"]
    assert set(conditions) == set(KEYS)
    assert all(conditions[key]["qualification"] == "admitted" for key in KEYS)

    source = [recovery_result, recovery_receipt, PRIOR / "SOURCE_READBACK.json", PRIOR / "QUEUE_EXIT"]
    source += [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit_stop.py")]
    source += [EXP / name for name in (
        "v2281_strong_common_comparison/independent_audit.py",
        "v2281_strong_common_comparison/qualify_capability.py",
        "v2305_crossing_brake/screen.py",
        "v2326_global_static_bound_allocator/run_fixed.py",
        "v2330_static_terminal_alignment/paired_drive.py",
        "v2352_online_entry_trace_validation/screen.py",
        "v2390_dense_causal_prospective/run.py",
        "v2385_shifted_certificates_attribution/screen.py",
        "v733_early_low_translation_scan/sensor_model.py",
    )]
    inherited = dict(base.read(PRIOR / "SOURCE_READBACK.json")["files"])
    for key in KEYS:
        scope = PRIOR / key
        receipt = helper.receipt(f"{PRIOR_WAVE}-{key.replace('_', '-')}-native-zero")
        terminal = scope / "REFERENCE/drive/RESULT.json"
        assert binder.bound_git(base, terminal, receipt)["release_id"] == conditions[key]["release_id"]
        source.extend((terminal, receipt, scope / "TASK.json", scope / "PUBLIC_MAP.json"))
        index = indexer.indexed_members(base, receipt, token)
        for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb"):
            path = terminal.parent / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[relative], relative
            inherited[relative] = index[relative]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source.append(once)
    frozen = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze two north dynamic stationary full-stop references", frozen, inherited)

    states = {key: {"qualification": "unexecuted", "new_physical_steps": 0} for key in KEYS}
    publications = []
    review, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert review.read_text().startswith("V2332 alternate dynamic phase closed")
        review.rename(saved)
    try:
        for key in KEYS:
            label = key.replace("_", "-")
            console = helper.invoke(base, label, "measure", 360)
            scope = OUT / key / "REFERENCE"
            drive = scope / "drive"
            terminal = drive / "RESULT.json"
            failure = drive / "FAILURE.json"
            authority = drive / "STOP_AUTHORITY.json"
            extra = [path for path in (authority, failure) if path.is_file()]
            receipt = helper.publish(base, label + "-full-stop", scope, [*source, frozen, console, *extra])
            publications.append(receipt)
            state = states[key]
            state["release_id"] = base.read(receipt)["release_id"]
            if not terminal.is_file():
                state["qualification"] = "technical_censor"
                state["new_physical_steps"] = base.read(failure).get("physical_steps")
                break
            binder.bound_git(base, terminal, receipt)
            result = base.read(terminal)
            state.update(qualification=result["qualification"], new_physical_steps=result["new_physical_steps"])
            if result["qualification"] == "admitted":
                for name in AUDITS:
                    artifact = drive / f"{name}.json"
                    binder.bound_git(base, artifact, receipt)
                    assert base.read(artifact)["passed"]
    finally:
        with base.locks():
            assert not review.exists()
            saved.rename(review)

    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    result = summary / "drive/RESULT.json"
    record.save(result, record.transport.encoded({
        "conditions": states, "new_formal_outcomes": 0,
        "known_physical_steps": sum(row["new_physical_steps"] or 0 for row in states.values()),
        "unknown_step_counts": sum(row["new_physical_steps"] is None for row in states.values()),
    }))
    receipt = helper.publish(base, "summary", summary, [*source, frozen, OUT / "OWNED_CHILD", *publications])
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
