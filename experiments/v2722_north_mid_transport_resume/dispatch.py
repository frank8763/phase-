"""Recover one interrupted transport and continue the untouched V2719 slots."""
from datetime import datetime, timedelta, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

from restore import recover, retry_asset_upload


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
MOVING = RUNS / "v2710_north_dynamic_moving_reference"
ZERO = RUNS / "v2706_north_dynamic_native_zero"
WAVE = "phase-v2722-north-mid-transport-resume"
ORIGINAL = RUNS / "v2719_north_mid_commitment"
ORIGINAL_WAVE = "phase-v2719-north-mid-commitment"
PHASES = ("horizontal_east_limit", "horizontal_west_limit")
ROOT_TICKS = dict.fromkeys(PHASES, 2200)
ANCHORS = {
    PHASES[0]: RUNS / "v2708_north_stationary_full_stop" / PHASES[0] / "REFERENCE/drive",
    PHASES[1]: RUNS / "v2709_north_stop_audit_continuation" / PHASES[1] / "REFERENCE/drive",
}
STRIP = (1.00, 1.64)
ARMS = {
    f"{key.removeprefix('horizontal_').removesuffix('_limit')}-{method.lower()}": (key, method)
    for methods in (("RP-CCR", "RP-CCR-AXIS"), ("RPP",), ("DWA",), ("MPPI",))
    for key in PHASES for method in methods
}
AUDITS = ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")
PHYSICAL_SECONDS = 2400


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert (ORIGINAL / "QUEUE_EXIT").read_text().strip() == "1"
    units = [ORIGINAL_WAVE, "phase-v2720-north-commitment-paper", "phase-v2721-north-mid-ablation-figure"]
    for unit in units:
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode != 0
    original_owners = (ORIGINAL / "OWNED_CHILD").read_text().splitlines()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    executed, untouched = tuple(ARMS)[:5], tuple(ARMS)[5:]
    assert executed[-1] == "east-rpp" and len(untouched) == 5
    assert len(original_owners) == len(executed)
    for label, line in zip(executed, original_owners, strict=True):
        unit, pid, ticks, prior_boot = line.split()
        assert unit == f"{ORIGINAL_WAVE}-{label}-capture"
        process = Path(f"/proc/{pid}/stat")
        if process.is_file():
            assert prior_boot != boot or process.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit
    assert all(not (ORIGINAL / label).exists() for label in untouched)
    registration = ORIGINAL / "ASSIGNMENTS.json"
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    assert base.read(registration)["arms"] == {label: list(pair) for label, pair in ARMS.items()}
    assert base.read(registration)["motion_block_cap"] == 2100
    original_api = base.transport_api

    def retry_blob_read(route, *, value=None):
        for attempt in range(3):
            try:
                return original_api(route, value=value)
            except (subprocess.TimeoutExpired, RuntimeError) as error:
                if value is not None or "/git/blobs/" not in route or attempt == 2:
                    raise
                if isinstance(error, RuntimeError) and not any(
                        code in str(error) for code in ("502", "503", "504", "timeout", "connection reset")):
                    raise
                time.sleep(2 * (attempt + 1))

    base.transport_api = record.transport.api = retry_blob_read
    retry_asset_upload(record)
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    original_frozen = ORIGINAL / "SOURCE_READBACK.json"
    inherited = dict(base.read(original_frozen)["files"])
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    journal = subprocess.check_output(["journalctl", "--user", "-u", ORIGINAL_WAVE, "-o", "cat", "--no-pager"])
    assert b"Empty reply from server" in journal
    journal_records = subprocess.check_output(["journalctl", "--user", "-u", ORIGINAL_WAVE, "-o", "json", "--no-pager"])
    started_us = int(json.loads(journal_records.splitlines()[0])["__REALTIME_TIMESTAMP"])
    started = datetime.fromtimestamp(started_us / 1e6, timezone.utc)
    deadline = started + timedelta(seconds=29995)

    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    failure = OUT / "ORIGINAL_TRANSPORT_FAILURE.console"
    record.save(failure, journal)
    original_east = ORIGINAL / "east-rpp/drive"
    old_closure = helper.receipt(ORIGINAL_WAVE + "-east-rpp")
    with base.locks():
        recovered = recover(base, old_closure.parent, original_east)
    assert recovered == old_closure
    states = {label: {"phase": phase, "method": method, "classification": "unexecuted"}
              for label, (phase, method) in ARMS.items()}
    original_receipts = []
    for label in executed:
        proof = helper.receipt(f"{ORIGINAL_WAVE}-{label}")
        drive = ORIGINAL / label / "drive"
        terminal = drive / "RESULT.json"
        for path in (terminal, *(drive / name for name in AUDITS)):
            binder.bound_git(base, path, proof)
            assert base.read(path)["passed"]
        original_receipts.append(proof)
        states[label] = {**base.read(terminal), "release_id": base.read(proof)["release_id"],
                         "evidence_wave": ORIGINAL_WAVE}
    source = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "restore.py", "run.py", "audit.py")]
    source.extend((once, failure, registration, original_frozen, ORIGINAL / "QUEUE.once", ORIGINAL / "QUEUE_EXIT",
                   ORIGINAL / "OWNED_CHILD", *original_receipts))
    frozen = OUT / "SOURCE_READBACK.json"
    freeze(base, record, source, "Bind the verified V2719 transport and untouched paired assignments", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    receipts = []
    for label in untouched:
        if datetime.now(timezone.utc) + timedelta(seconds=PHYSICAL_SECONDS + 180) > deadline:
            break
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", PHYSICAL_SECONDS)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        drive = scope / "drive"
        extra = [drive / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl") if (drive / name).is_file()]
        proof = helper.publish(base, label, scope, [*source, frozen, console, *extra])
        receipts.append(proof)
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, proof)
            states[label].update(classification="technical_censor", failure=base.read(failure), evidence_wave=WAVE)
            break
        for path in (result, *(drive / name for name in AUDITS)):
            binder.bound_git(base, path, proof)
            assert base.read(path)["passed"]
        states[label] = {**base.read(result), "release_id": base.read(proof)["release_id"], "evidence_wave": WAVE}
    scope = OUT / "SUMMARY"
    (scope / "drive").mkdir(parents=True)
    result = scope / "drive/RESULT.json"
    record.save(result, record.transport.encoded({
        "layout": "north_shifted_west_opening", "anchor": "natural_reset_2200", "motion_block_cap": 2100,
        "four_method_assignments": 8, "additional_rpccr_ablation_assignments": 2, "arms": states,
        "original_queue_exit": 1, "recovered_transport_only": "east-rpp", "new_assignments": 0,
    }))
    owner = OUT / "OWNED_CHILD"
    receipt = helper.publish(base, "summary", scope, [*source, frozen, *receipts,
                            *([owner] if owner.is_file() else [])])
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
