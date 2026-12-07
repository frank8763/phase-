"""Bind and archive the two-tape saved certificate diagnostic."""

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
PRIOR = RUNS / "v2824_north_offset_dynamic_pair"
RECOVERY = RUNS / "v2825_staggered_positive_audit_recovery"
CONTINUED = RUNS / "v2826_staggered_dynamic_unused_slots"
WAVE = "phase-v2841-staggered-refusal-segments"
OVERRIDES = "north_staggered_opening_negative_offset_positive_axis_limit"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


original = load(EXP / PRIOR.name / "dispatch.py", "phase_v2841_frozen_scope")
ANCHORS, MOVING, ROOT_TICKS, ZERO = original.ANCHORS, original.MOVING, original.ROOT_TICKS, original.ZERO
GRID, STRIP, ARMS = original.GRID, original.STRIP, original.ARMS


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
    for folder in (RECOVERY, CONTINUED, RUNS / "v2840_dynamic_refusal_gate_readout"):
        assert (folder / "QUEUE_EXIT").read_text().strip() == "0"
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "0"

    full = PRIOR / "positive-rp-ccr/drive"
    axis = CONTINUED / "positive-rp-ccr-axis/drive"
    repaired = RECOVERY / "drive"
    stats = RUNS / "v2827_staggered_dynamic_readout/drive/RESULT.json"
    previous = RUNS / "v2840_dynamic_refusal_gate_readout/drive/RESULT.json"
    summary = base.read(stats)
    assert summary["arms"]["positive-rp-ccr"]["original_classification"] == "technical_censor"
    assert all(summary["arms"][key]["classification"] == "safety_refusal"
               for key in ("positive-rp-ccr", "positive-rp-ccr-axis"))
    bindings = [
        ("phase-v2824-north-offset-dynamic-pair-positive-rp-ccr",
         [full / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "INDEPENDENT_AUDIT.json", "REPLAY.json")], tapes(full)),
        ("phase-v2825-staggered-positive-audit-recovery-audit",
         [repaired / name for name in ("RESULT.json", "RECONSTRUCTED_DECISIONS.jsonl", "TRAJECTORY_AUDIT.json")], []),
        ("phase-v2826-staggered-dynamic-unused-slots-positive-rp-ccr-axis",
         [axis / name for name in ("RESULT.json", "DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "REPLAY.json", "TRAJECTORY_AUDIT.json")], tapes(axis)),
        ("phase-v2827-staggered-dynamic-readout", [stats], []),
    ]
    scope = all(not (OUT / name).exists() for name in ("QUEUE.once", "OWNED_CHILD", "drive", "SOURCE_READBACK.json"))
    assert scope
    units = subprocess.check_output(["systemctl", "--user", "list-units", "--no-legend", "phase-v2841*-screen.service"], text=True)
    assert not units.strip()
    source_freezes = [PRIOR / "SOURCE_READBACK.json", CONTINUED / "SOURCE_READBACK.json"]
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
    prior_proof = RUNS / "phase-v2840-dynamic-refusal-gate-readout-20261207-transport/REMOTE_CLOSURE.json"
    for name, digest in verify(base, indexer, token, prior_proof, [previous]).items():
        assert inherited.setdefault(name, digest) == digest
    assert (full / "DECISIONS.jsonl").read_bytes() == (repaired / "RECONSTRUCTED_DECISIONS.jsonl").read_bytes()
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    assert time.monotonic() - start < 600
    once, owner, frozen, assignment = (OUT / name for name in
                                       ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json", "ASSIGNMENTS.json"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    plan = [{"method": method, "drive": str(drive.relative_to(ROOT)), "audit_drive": str(audit.relative_to(ROOT)),
             "terminal_native": tick, "certificates": {"motion": motions, "standalone_brake": brakes}}
            for method, drive, audit, tick, motions, brakes in
            (("RP-CCR", full, repaired, 3295, 98, 15), ("RP-CCR-AXIS", axis, axis, 3290, 91, 14))]
    record.save(assignment, record.transport.encoded(plan))
    sources = [*source_freezes, *receipts, prior_proof, previous, stats, assignment, once,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Bind the two saved Phase motion and brake segment audits", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert "V2841" in gate.read_text() and not held.exists() and time.monotonic() - start < 750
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
    assert len(data["full"]["rows"]) == 8 and len(data["axis"]["rows"]) == 7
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
