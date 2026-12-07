"""Freeze and archive an audit-only view of the original censored arm."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2824_north_offset_dynamic_pair"
WAVE = "phase-v2825-staggered-positive-audit-recovery"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


original = load(EXP / PRIOR.name / "dispatch.py", "phase_v2825_original_inputs")
ANCHORS, MOVING, ROOT_TICKS, ZERO = original.ANCHORS, original.MOVING, original.ROOT_TICKS, original.ZERO
GRID, STRIP, ARMS = original.GRID, original.STRIP, original.ARMS


def main():
    assert os.sched_getaffinity(0) == {5}
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "0"
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    summary, frozen = (PRIOR / name for name in ("SUMMARY/drive/RESULT.json", "SOURCE_READBACK.json"))
    old_summary = helper.receipt("phase-v2824-north-offset-dynamic-pair-summary")
    old_arm = helper.receipt("phase-v2824-north-offset-dynamic-pair-positive-rp-ccr")
    inherited = dict(base.read(frozen)["files"])

    def add(entries):
        for name, digest in entries.items():
            assert inherited.setdefault(name, digest) == digest, name

    add(verify(base, indexer, token, old_summary, [summary, frozen]))
    arm = PRIOR / "positive-rp-ccr/drive"
    reports = [arm / name for name in ("FAILURE.json", "INDEPENDENT_AUDIT.json", "REPLAY.json",
               "DECISIONS.jsonl", "NATIVE_REPLIES.jsonl")]
    tape = [arm / "vehicle" / name for name in ("SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz",
            "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz")]
    add(verify(base, indexer, token, old_arm, [*reports, *tape], release_only=tape))
    states = base.read(summary)["arms"]
    assert states["positive-rp-ccr"]["classification"] == "technical_censor"
    assert all(row["classification"] == "unexecuted" for name, row in states.items() if name != "positive-rp-ccr")
    assert base.read(reports[0])["physical_steps"] == 5495
    assert all(base.read(path)["passed"] for path in reports[1:3])
    assert "has no attribute 'modules'" in (PRIOR / "positive-rp-ccr-capture.console").read_text()
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    cutoff = datetime.fromisoformat(base.read(PRIOR / "PRECLAIM_FAILURE_01/RESULT.json")["cutoff"])
    assert (cutoff - datetime.now(timezone.utc)).total_seconds() > 1200

    once, owner, source = (OUT / name for name in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    files = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    files.extend((once, summary, frozen, old_summary, old_arm, *reports))
    freeze(base, record, files, "Bind the independent auditor to the archived staggered positive capture",
           source, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert "V2825" in gate.read_text() and not held.exists()
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "capture", 900)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    drive = OUT / "drive"
    extras = [p for p in (drive / "RECONSTRUCTED_DECISIONS.jsonl", drive / "TRAJECTORY_AUDIT.json") if p.is_file()]
    receipt = helper.publish(base, "audit", OUT, [*files, source, owner, console, *extras])
    outcome = drive / "RESULT.json"
    if not outcome.is_file():
        verify(base, indexer, token, receipt, [drive / "FAILURE.json"])
        raise RuntimeError("The saved causal audit did not close")
    verify(base, indexer, token, receipt, [outcome, *extras])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
