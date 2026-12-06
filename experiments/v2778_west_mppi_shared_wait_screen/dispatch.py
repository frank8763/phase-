"""Bind the four identical west prefixes and one still-untested MPPI root."""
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
PARENT = RUNS / "v2774_west_negative_five_arm"
PARENT_WAVE = "phase-v2774-west-negative-five-arm"
WAVE = "phase-v2778-west-mppi-shared-wait-screen"
PRECEDING = (PARENT_WAVE, "phase-v2775-south-refresh-audit-recovery",
             "phase-v2776-west-and-south-paper-readout", "phase-v2777-west-matched-speed-qualification")
WAITING = ("rp-ccr", "rp-ccr-axis", "rpp", "dwa")
TICK = 7525


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    limit = time.monotonic() + 25000
    while any(subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0
              for unit in PRECEDING):
        assert time.monotonic() < limit
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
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
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]

    def bind(tag, *small):
        receipt = helper.receipt(tag)
        index = indexer.indexed_members(base, receipt, token)
        for path in small:
            proof = binder.bound_git(base, path, receipt)
            name = str(path.relative_to(ROOT))
            assert index[name] == proof["git_readback"]["files"][name], name
        sources.extend((receipt, *small))
        return index

    ledger = PARENT / "SUMMARY/drive/RESULT.json"
    source = PARENT / "SOURCE_READBACK.json"
    bind(PARENT_WAVE + "-summary", ledger, source)
    arms = base.read(ledger)["arms"]
    assert arms["mppi"]["classification"] == "safety_refusal" and arms["mppi"]["movement_native"] == 80
    assert arms["mppi"]["causal_wait_blocks"] == 0
    assert all(arms[label]["causal_wait_blocks"] == 3 for label in WAITING)
    bind(PARENT_WAVE + "-mppi", PARENT / "mppi/drive/RESULT.json")
    inherited = dict(base.read(source)["files"])
    for label in WAITING:
        drive = PARENT / label / "drive"
        metadata = [drive / filename for filename in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
                                                        "TRAJECTORY_AUDIT.json", "DECISIONS.jsonl", "NATIVE_REPLIES.jsonl")]
        index = bind(f"{PARENT_WAVE}-{label}", *metadata)
        for path in [*metadata, *(drive / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz",
                     "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz"))]:
            name = str(path.relative_to(ROOT))
            assert inherited.setdefault(name, index[name]) == index[name]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Bind all four measured west wait prefixes for the MPPI screen", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    drive = OUT / "drive"
    terminal = drive / "RESULT.json"
    extra = [path for path in (drive / "CANDIDATES.jsonl", drive / "PROPOSALS.json") if path.is_file()]
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, *extra])
    index = indexer.indexed_members(base, receipt, token)
    for path in [*(extra), terminal if terminal.is_file() else drive / "FAILURE.json"]:
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
    result = base.read(terminal)
    assert result["root_native"] == TICK and result["new_vehicle_steps"] == result["new_physical_replay_steps"] == 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
