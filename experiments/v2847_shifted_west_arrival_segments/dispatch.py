"""Bind and archive the matched negative-phase segment diagnostic."""

from concurrent.futures import ThreadPoolExecutor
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
PARENT = RUNS / "v2719_north_mid_commitment"
RECONCILED = RUNS / "v2723_north_commitment_continuation_paper"
WAVE = "phase-v2847-shifted-west-arrival-segments"
OVERRIDES = "horizontal_east_limit"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


original = load(EXP / PARENT.name / "dispatch.py", "phase_v2847_frozen_scope")
ANCHORS, MOVING, ROOT_TICKS, ZERO = original.ANCHORS, original.MOVING, original.ROOT_TICKS, original.ZERO
STRIP, ARMS = original.STRIP, original.ARMS


def tapes(drive):
    return [drive / "vehicle" / name for name in ("SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz",
                                                  "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz")]


def main():
    assert os.sched_getaffinity(0) == {5}
    start = time.monotonic()
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2833_staggered_terminal_unused_screen/git_transport.py").read_small_assets(record)
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"], timeout=10).stdout.decode().strip()
    assert (PARENT / "QUEUE_EXIT").read_text().strip() == "1" and (PARENT / "QUEUE.once").is_file()
    for folder in (RECONCILED, RUNS / "v2846_north_offset_segment_manuscript"):
        assert (folder / "QUEUE_EXIT").read_text().strip() == "0"

    full = PARENT / "east-rp-ccr/drive"
    axis = PARENT / "east-rp-ccr-axis/drive"
    stats = RECONCILED / "drive/RESULT.json"
    previous = RUNS / "v2845_offset_north_arrival_segments/drive/RESULT.json"
    ledger = base.read(stats)
    assert ledger["paired"]["east"]["arrival_effect"] == 1
    assert ledger["arms"]["east-rp-ccr"]["classification"] == "strict_arrival"
    assert ledger["arms"]["east-rp-ccr-axis"]["classification"] == "safety_refusal"
    bindings = [
        (f"phase-v2719-north-mid-commitment-{slot}",
         [drive / name for name in ("RESULT.json", "DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "REPLAY.json", "TRAJECTORY_AUDIT.json")],
         tapes(drive))
        for slot, drive in (("east-rp-ccr", full), ("east-rp-ccr-axis", axis))
    ]
    bindings.append(("phase-v2723-north-commitment-continuation-paper-readout", [stats], []))
    bindings.append(("phase-v2845-offset-north-arrival-segments-segments", [previous], []))
    scope = all(not (OUT / name).exists() for name in ("QUEUE.once", "OWNED_CHILD", "drive", "SOURCE_READBACK.json"))
    assert scope
    units = subprocess.check_output(["systemctl", "--user", "list-units", "--no-legend", "phase-v2847*-screen.service"], text=True)
    assert not units.strip()
    source_freezes = [PARENT / "SOURCE_READBACK.json"]
    inherited = {}
    for path in source_freezes:
        for name, digest in base.read(path)["files"].items():
            assert inherited.setdefault(name, digest) == digest

    def check(binding):
        tag, files, raw = binding
        receipt = helper.receipt(tag)
        return receipt, verify(base, indexer, token, receipt, [*files, *raw], release_only=raw)

    receipts = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for receipt, verified in pool.map(check, bindings):
            receipts.append(receipt)
            for name, digest in verified.items():
                assert inherited.setdefault(name, digest) == digest
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    assert time.monotonic() - start < 600
    once, owner, frozen, assignment = (OUT / name for name in
                                       ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json", "ASSIGNMENTS.json"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    plan = [{"method": method, "drive": str(drive.relative_to(ROOT)),
             "recorded_disposition": disposition, "certificates": {"motion": motions, "standalone_brake": brakes}}
            for method, drive, disposition, motions, brakes in
            (("RP-CCR", full, "strict_arrival", 23, 8),
             ("RP-CCR-AXIS", axis, "safety_refusal", 32, 6))]
    record.save(assignment, record.transport.encoded(plan))
    sources = [*source_freezes, *receipts, previous, stats, assignment, once,
               EXP / "v2841_staggered_refusal_segments/run.py",
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Bind the shifted-west north arrival-pair segment audit", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert "V2847" in gate.read_text() and not held.exists() and time.monotonic() - start < 750
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 900)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    outcome = OUT / "drive/RESULT.json"
    receipt = helper.publish(base, "segments", OUT, [*sources, frozen, owner, console])
    terminal = outcome if outcome.exists() else outcome.with_name("FAILURE.json")
    verify(base, indexer, token, receipt, [terminal])
    data = base.read(outcome)
    assert len(data["full"]["rows"]) == 4 and len(data["axis"]["rows"]) == 5
    assert all(data[key] == 0 for key in ("new_vehicle_steps", "new_native_queries",
                                          "new_physical_replay_steps", "new_formal_assignments"))


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
