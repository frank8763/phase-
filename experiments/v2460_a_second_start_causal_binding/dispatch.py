"""Bind the original V2456 records before running the missing audit."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2460-a-second-start-causal-binding"
CASE = "visible_crossing_A"
ARMS = ("stationary", "active")
ORIGINAL = RUNS / "v2456_a_second_start_phase_transfer"
CELL = ORIGINAL / "p1-original-seed"
PARENT = RUNS / "v2441_second_a_active_observation"
REFERENCE = RUNS / "v2362_crossing_a_second_visible_reference"
SCREEN = RUNS / "v2442_second_a_transfer_screen"
ORIGINAL_WAVE = "phase-v2456-a-second-start-phase-transfer"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def wait_for_original():
    terminal = ORIGINAL / "QUEUE_EXIT"
    deadline = time.monotonic() + 600
    while not terminal.is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", ORIGINAL_WAVE]).returncode == 0
        time.sleep(5)
    assert terminal.read_text().strip() == "1"
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for row in (ORIGINAL / "OWNED_CHILD").read_text().splitlines():
        unit, pid, start, recorded_boot = row.split()
        try:
            ticks = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
        except FileNotFoundError:
            continue
        assert recorded_boot != boot or ticks != start, unit


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_for_original()
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    ledger = ORIGINAL / "ASSIGNMENTS.json"
    states = base.read(ledger)
    assert all(states[arm]["classification"] == "technical_censor" for arm in ARMS)
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    lines = subprocess.check_output(["journalctl", "--user-unit=" + ORIGINAL_WAVE, "-n", "18",
                                     "--no-pager", "-o", "cat"], text=True)
    error = lines[lines.rindex("Traceback"):]
    assert "FileNotFoundError" in error and "/SUMMARY/drive/RESULT.json" in error
    saved_error = OUT / "ORIGINAL_SUMMARY_FAILURE.console"
    record.save(saved_error, error.encode())
    source = [once, ledger, ORIGINAL / "QUEUE_EXIT", ORIGINAL / "OWNED_CHILD", saved_error,
              *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    source += [helper.receipt(tag) for tag in (
        "phase-v2458-a-second-start-audit-recovery-readout",
        "phase-v2459-a-second-start-certificate-diagnosis-readout",
    )]
    source += [EXP / name for name in (
        "v2458_a_second_start_audit_recovery/run.py",        "v2443_second_a_paired_navigation/run.py", "v2439_a_causal_paired_navigation/run.py",
        "v2437_a_causal_full_ray_history/screen.py", "v2424_exact_ray_observation_support/rays.py",
        "v2352_online_entry_trace_validation/screen.py", "v2385_shifted_certificates_attribution/screen.py",
    )]
    inherited = {}
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for arm in ("entry", *ARMS):
        if arm == "entry":
            scope = CELL / CASE / "REFERENCE/drive"
            receipt = helper.receipt(ORIGINAL_WAVE + "-measurement")
            terminal = scope / "RESULT.json"
            metadata = [terminal]
            recorded = ["SETUP.json", "SENSORS.json.gz", "INITIAL_STATE.npz"]
        else:
            directory = CELL / arm
            scope = directory / CASE / "NAVIGATE/drive"
            receipt = helper.receipt(f"{ORIGINAL_WAVE}-{arm}-physical")
            terminal = scope / "FAILURE.json"
            failure = base.read(terminal)
            assert failure["stage"] == "REPLAY_AND_AUDIT" and failure["actual_native"] == failure["recorded_native"]
            assert base.read(receipt)["release_id"] == states[arm]["release"]
            replay, audit = (scope / name for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json"))
            assert all(base.read(path)["passed"] for path in (replay, audit))
            metadata = [terminal, replay, audit, scope / "CAPABILITY_SUMMARY.json", scope / "ACTIVE_OBSERVATION.jsonl",
                        directory / "CANDIDATE_TASKS.json", directory / "INITIAL_CERTIFICATE.json"]
            recorded = ["SETUP.json", "SENSORS.json.gz", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json"]
        for path in metadata:
            binder.bound_git(base, path, receipt)
        source.extend([receipt, *metadata])
        index = indexer.indexed_members(base, receipt, token)
        for name in recorded:
            path = scope / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[relative]
            inherited[relative] = index[relative]
    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Bind the measured first packet for each second-start audit", proof, inherited)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, "original", "audit", 300)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner = OUT / "OWNED_CHILD"
    output = OUT / "drive/RESULT.json"
    receipt = helper.publish(base, "readout", OUT, [
        *source, proof, console, *([owner] if owner.is_file() else []),
    ])
    binder.bound_git(base, output, receipt)
    assert base.read(output)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
