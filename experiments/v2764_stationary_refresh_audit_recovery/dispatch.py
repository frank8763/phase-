"""Bind the V2761 failure and recorded tape before one isolated recovery."""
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
FAILED = RUNS / "v2761_north_positive_causal_refresh"
FAILED_WAVE = "phase-v2761-north-positive-causal-refresh"
WAVE = "phase-v2764-stationary-refresh-audit-recovery"
PRECEDING = ("phase-v2762-certified-speed-paper-readout", "phase-v2763-certified-speed-matched-admission")
TAPE = ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "CONTACTS.json.gz",
        "SENSORS.json.gz", "scene_model.mjb")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    limit = time.monotonic() + 63000
    while any(subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0
              for unit in (*PRECEDING, FAILED_WAVE)):
        assert time.monotonic() < limit
        time.sleep(8)
    assert (FAILED / "QUEUE_EXIT").read_text().strip() == "1" and (FAILED / "QUEUE.once").is_file()
    actual = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for unit, pid, ticks, boot in (line.split() for line in (FAILED / "OWNED_CHILD").read_text().splitlines()):
        process = Path("/proc") / pid / "stat"
        if process.is_file():
            assert boot != actual or process.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit

    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    proof = helper.receipt(FAILED_WAVE + "-readout")
    indexed = indexer.indexed_members(base, proof, token)
    drive = FAILED / "drive"
    verification = [drive / name for name in ("FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "REFRESH_AUTHORITY.json",
                                             "CAPABILITY_SUMMARY.json", "SOURCE_MANIFEST.json")]
    original_source = FAILED / "SOURCE_READBACK.json"
    original_log = FAILED / "stationary-capture.console"
    for path in (original_source, original_log, *verification):
        info = binder.bound_git(base, path, proof)
        name = str(path.relative_to(ROOT))
        assert info["git_readback"]["files"][name] == indexed[name], name
    assert "module 'run' has no attribute 'drive'" in original_log.read_text()
    assert base.read(drive / "FAILURE.json")["physical_steps"] == 8300
    assert not (drive / "RESULT.json").exists() and not (drive / "METHOD_SCREEN.json").exists()
    assert not any(FAILED.glob("*/PROPOSALS.json"))
    replay, audit, authority, capability = (base.read(drive / (name + ".json")) for name in
                                          ("REPLAY", "INDEPENDENT_AUDIT", "REFRESH_AUTHORITY", "CAPABILITY_SUMMARY"))
    assert replay["passed"] and replay["maximum_qpos_qvel_ctrl_mocap_error"] == replay["contact_mismatched_ticks"] == 0
    assert audit["passed"] and audit["bad_contacts"] == capability["solver_calls"] == 0
    assert replay["replay_native"] == audit["actual_native"] == authority["end_native"] == 8300
    assert audit["minimum_clearance_m"] >= 0.15 and authority["start_native"] == 6100 and authority["proof"]["admitted"]

    inherited = dict(base.read(original_source)["files"])
    for path in [*verification, *(drive / "vehicle" / member for member in TAPE),
                 *(EXP / FAILED.name / name for name in ("dispatch.py", "run.py", "audit.py"))]:
        name = str(path.relative_to(ROOT))
        assert inherited.setdefault(name, indexed[name]) == indexed[name]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    owner.touch(exist_ok=False)
    sources = [once, proof, original_source, original_log, FAILED / "QUEUE_EXIT", *verification,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Freeze the saved stationary refresh audit recovery", frozen, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 1200)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    new = OUT / "drive"
    extras = [path for path in (new / "TRAJECTORY_AUDIT.json", new / "METHOD_SCREEN.json",
                                new / "RECONSTRUCTED_ENDPOINT.json") if path.is_file()]
    extras.extend(sorted(OUT.glob("*/CANDIDATES.jsonl")) + sorted(OUT.glob("*/PROPOSALS.json")))
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, *extras])
    index = indexer.indexed_members(base, receipt, token)
    for path in [*extras, *(p for p in (new / "RESULT.json", new / "FAILURE.json") if p.is_file())]:
        verified = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert verified["git_readback"]["files"][name] == index[name]
    result = base.read(new / "RESULT.json")
    assert result["passed"] and result["new_vehicle_steps"] == result["new_physical_replay_steps"] == 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
