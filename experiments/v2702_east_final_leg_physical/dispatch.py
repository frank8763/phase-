"""Bind and execute the final leg from the audited fourth cusp."""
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
PREFIX = RUNS / "v2701_east_fourth_leg_physical"
QUALIFICATION = RUNS / "v2674_prospective_braked_reference_screen"
GRID = RUNS / "v2683_east_signed_native_entry/grid"
KEY, METHODS = "east_offset_approach_bar", ("RP-CCR",)
WAVE = "phase-v2702-east-final-leg-physical"
BASE_CAPTURE = RUNS / "v2691_signed_cusp_capture_entry"
BASE_AUDIT = RUNS / "v2692_signed_cusp_duplicate_scan_audit"
STARTUP = RUNS / "v2690_signed_cusp_source_clock_recovery"
FAILED = RUNS / "v2689_signed_cusp_postbrake_physical"
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    terminal = PREFIX / "QUEUE_EXIT"
    while not terminal.is_file():
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2701-east-fourth-leg-physical"])
        if active.returncode and not terminal.is_file():
            raise RuntimeError("The fourth-leg test has no owned terminal state")
        time.sleep(3)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PREFIX)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    anchor = helper.receipt("phase-v2701-east-fourth-leg-physical-physical")
    proof = PREFIX / "SOURCE_READBACK.json"
    anchor_drive = PREFIX / "rp-ccr/drive"
    result = anchor_drive / "RESULT.json"
    anchored = [anchor_drive / name for name in ("SIGNED_BLOCKS.jsonl", *(f"{audit}.json" for audit in AUDITS))]
    for path in (proof, result, *anchored):
        binder.bound_git(base, path, anchor)
    closed = base.read(result)
    assert closed["passed"] and closed["physical_steps"] == 20320 and closed["fourth_leg_stopped_cusp"]
    assert closed["termination"] == "fourth_leg_block_complete"
    assert all(base.read(path)["passed"] for path in anchored[1:])
    inherited = base.read(proof)["files"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    indexed = indexer.indexed_members(base, anchor, token)
    for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "CONTACTS.json.gz", "BODY_COMMANDS.json"):
        path = str((anchor_drive / "vehicle" / name).relative_to(ROOT))
        assert inherited.setdefault(path, indexed[path]) == indexed[path], path
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [proof, result, anchor, *anchored, once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py", "static_policy.py"))]
    freeze(base, record, sources, "Freeze the measured last-cusp start and original final leg", remote, inherited)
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
