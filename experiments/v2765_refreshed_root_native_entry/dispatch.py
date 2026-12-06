"""Bind the independent audit and launch the one unused endpoint screen."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
FAILED = RUNS / "v2761_north_positive_causal_refresh"
RECOVERY = RUNS / "v2764_stationary_refresh_audit_recovery"
RECOVERY_WAVE = "phase-v2764-stationary-refresh-audit-recovery"
WAVE = "phase-v2765-refreshed-root-native-entry"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", RECOVERY_WAVE]).returncode != 0
    for scope in (FAILED, RECOVERY):
        assert (scope / "QUEUE_EXIT").read_text().strip() == "1" and (scope / "QUEUE.once").is_file()
        assert not any(scope.glob("*/PROPOSALS.json")) and not any(scope.glob("*/CANDIDATES.jsonl"))
        assert not (scope / "drive/METHOD_SCREEN.json").exists()
    boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for unit, pid, ticks, boot in (line.split() for line in (RECOVERY / "OWNED_CHILD").read_text().splitlines()):
        process = Path("/proc") / pid / "stat"
        if process.is_file():
            assert boot != boot_id or process.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit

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
    proof = helper.receipt(RECOVERY_WAVE + "-readout")
    indexed = indexer.indexed_members(base, proof, token)
    original = RECOVERY / "SOURCE_READBACK.json"
    audit = RECOVERY / "drive/TRAJECTORY_AUDIT.json"
    failure = RECOVERY / "drive/FAILURE.json"
    console = RECOVERY / "saved-screen.console"
    sources = [proof, original, audit, failure, console, RECOVERY / "QUEUE_EXIT",
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    for path in (original, audit, failure, console):
        info = binder.bound_git(base, path, proof)
        name = str(path.relative_to(ROOT))
        assert info["git_readback"]["files"][name] == indexed[name], name
    assert "find_spec(\"rpccr_planner\")" in console.read_text()
    verified = base.read(audit)
    assert verified["passed"] and verified["new_stationary_native"] == 2200
    assert verified["maximum_actor_coverage_gap_m"] == verified["maximum_actuator_error"] == 0
    assert verified["minimum_physical_reserve_m"] >= 0

    inherited = dict(base.read(original)["files"])
    name = str(audit.relative_to(ROOT))
    inherited[name] = indexed[name]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name
    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Freeze the audited stationary endpoint native entry", frozen, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 900)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    output = OUT / "drive"
    extras = [path for path in (output / "METHOD_SCREEN.json", output / "RECONSTRUCTED_ENDPOINT.json") if path.is_file()]
    extras.extend(sorted(OUT.glob("*/CANDIDATES.jsonl")) + sorted(OUT.glob("*/PROPOSALS.json")))
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, *extras])
    index = indexer.indexed_members(base, receipt, token)
    for path in [*extras, *(p for p in (output / "RESULT.json", output / "FAILURE.json") if p.is_file())]:
        checked = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert checked["git_readback"]["files"][name] == index[name]
    result = base.read(output / "RESULT.json")
    assert result["passed"] and result["new_vehicle_steps"] == result["new_physical_replay_steps"] == 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
