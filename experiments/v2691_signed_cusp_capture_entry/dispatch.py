"""Continue the original certified request after the command-clock comparison repair."""
from datetime import datetime, timezone
import importlib.util
import os
import subprocess
import time
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PARENT = RUNS / "v2685_east_static_four_methods"
DRIVE = PARENT / "rp-ccr/drive"
PRIOR = RUNS / "v2688_signed_cusp_postbrake"
QUALIFICATION = RUNS / "v2674_prospective_braked_reference_screen"
GRID = RUNS / "v2683_east_signed_native_entry/grid"
KEY, METHODS = "east_offset_approach_bar", ("RP-CCR",)
FAILED = RUNS / "v2689_signed_cusp_postbrake_physical"
STARTUP = RUNS / "v2690_signed_cusp_source_clock_recovery"
WAVE = "phase-v2691-signed-cusp-capture-entry"
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (STARTUP / "QUEUE_EXIT").is_file():
        running = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2690-signed-cusp-source-clock-recovery"])
        if running.returncode and not (STARTUP / "QUEUE_EXIT").is_file():
            raise RuntimeError("The startup correction has no owned terminal state")
        time.sleep(2)
    assert (STARTUP / "QUEUE_EXIT").read_text().strip() == "1"
    while not (FAILED / "QUEUE_EXIT").is_file():
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2689-signed-cusp-postbrake-physical"])
        if active.returncode and not (FAILED / "QUEUE_EXIT").is_file():
            raise RuntimeError("The original continuation has no owned terminal state")
        time.sleep(2)
    assert (FAILED / "QUEUE_EXIT").read_text().strip() == "1"
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    receipt = helper.receipt("phase-v2688-signed-cusp-postbrake-readout")
    proof, result = PRIOR / "SOURCE_READBACK.json", PRIOR / "drive/RESULT.json"
    for path in (proof, result):
        binder.bound_git(base, path, receipt)
    qualified = base.read(result)
    assert qualified["native_tick"] == 5440 and qualified["completed"]
    selected = next(row for row in qualified["variants"]["reverse_cusp_pose"]["certificates"] if row["selected_by_original_gate"])
    assert selected["duration"] == 400 and selected["proof"]["admitted"]
    failed_receipt = helper.receipt("phase-v2689-signed-cusp-postbrake-physical-physical")
    failed_source = FAILED / "SOURCE_READBACK.json"
    failed_drive = FAILED / "rp-ccr/drive"
    for path in (failed_source, failed_drive / "FAILURE.json", FAILED / "rp-ccr-capture.console"):
        binder.bound_git(base, path, failed_receipt)
    assert base.read(failed_drive / "FAILURE.json")["physical_steps"] == 5440
    assert 'assert original == json.loads(json.dumps(vehicle.commands[:vehicle.count]))' in (FAILED / "rp-ccr-capture.console").read_text()
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    indexed = indexer.indexed_members(base, failed_receipt, token)
    startup_receipt = helper.receipt("phase-v2690-signed-cusp-source-clock-recovery-physical")
    startup_source = STARTUP / "SOURCE_READBACK.json"
    startup_failure = STARTUP / "rp-ccr/drive/FAILURE.json"
    startup_console = STARTUP / "rp-ccr-capture.console"
    for path in (startup_source, startup_failure, startup_console):
        binder.bound_git(base, path, startup_receipt)
    assert "cannot import name 'STOP'" in startup_console.read_text()
    assert not (STARTUP / "rp-ccr/drive/vehicle").exists()
    inherited = base.read(startup_source)["files"]
    for name in ("NATIVE_TRACE.npz", "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz"):
        rel = str((failed_drive / "vehicle" / name).relative_to(ROOT))
        assert inherited.setdefault(rel, indexed[rel]) == indexed[rel]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [proof, result, receipt, failed_source, failed_drive / "FAILURE.json", failed_receipt, startup_source, startup_failure, startup_console, startup_receipt, once,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py", "static_policy.py"))]
    freeze(base, record, sources, "Freeze the capture import repair before the unexecuted continuation", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "rp-ccr", "capture", 2400)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    scope = OUT / "rp-ccr"
    drive = scope / "drive"
    extras = [drive / name for name in ("SIGNED_BLOCKS.jsonl", "NATIVE_REPLIES.jsonl", "CAUSAL_AUDIT.json", "SOURCE_MANIFEST.json")
              if (drive / name).is_file()]
    publication = helper.publish(base, "physical", scope, [*sources, remote, console, OUT / "OWNED_CHILD", *extras])
    if not (drive / "RESULT.json").is_file():
        binder.bound_git(base, drive / "FAILURE.json", publication)
        raise RuntimeError("The one conditional physical continuation closed with a technical failure")
    for path in (drive / "RESULT.json", *(drive / f"{name}.json" for name in AUDITS)):
        binder.bound_git(base, path, publication)
        assert base.read(path)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
