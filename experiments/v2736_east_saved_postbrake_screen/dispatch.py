"""Bind the final east refusal tapes and publish the bounded zero-step screen."""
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
EAST = RUNS / "v2734_east_dynamic_paired_transfer"
EAST_WAVE = "phase-v2734-east-dynamic-paired-transfer"
READOUT = RUNS / "v2735_dynamic_layout_transfer_readout"
READOUT_WAVE = "phase-v2735-dynamic-layout-transfer-readout"
WAVE = "phase-v2736-east-saved-postbrake-screen"
FULL = ("positive-rp-ccr", "negative-rp-ccr")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (READOUT / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", READOUT_WAVE]).returncode:
            assert (READOUT / "QUEUE_EXIT").is_file(), "Paper readout lacks an owned terminal ledger"
            break
        time.sleep(8)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (EAST, READOUT):
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    physical_proof = helper.receipt(EAST_WAVE + "-summary")
    paper_proof = helper.receipt(READOUT_WAVE + "-readout")
    summary, source_readback = (EAST / name for name in ("SUMMARY/drive/RESULT.json", "SOURCE_READBACK.json"))
    paper = READOUT / "drive/RESULT.json"
    binder.bound_git(base, summary, physical_proof)
    binder.bound_git(base, source_readback, physical_proof)
    binder.bound_git(base, paper, paper_proof)
    ledger = base.read(summary)["arms"]
    assert base.read(paper)["arms"]["east"] == ledger
    inherited = dict(base.read(source_readback)["files"])
    available = {}
    sources = [summary, source_readback, physical_proof, paper, paper_proof,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    for label in FULL:
        row = ledger[label]
        available[label] = row["classification"] == "safety_refusal" and row.get("passed")
        if not available[label]:
            continue
        drive = EAST / label / "drive"
        receipt = helper.receipt(f"{EAST_WAVE}-{label}")
        index = indexer.indexed_members(base, receipt, token)
        assert base.read(receipt)["release_id"] == row["release_id"]
        sources.append(receipt)
        for name in ("RESULT.json", "REPLAY.json", "TRAJECTORY_AUDIT.json", "INDEPENDENT_AUDIT.json", "DECISIONS.jsonl", "NATIVE_REPLIES.jsonl"):
            path = drive / name
            binder.bound_git(base, path, receipt)
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[relative]
            sources.append(path)
        assert base.read(drive / "RESULT.json")["stop_native"] == 2200
        for name in ("REPLAY.json", "TRAJECTORY_AUDIT.json", "INDEPENDENT_AUDIT.json"):
            assert base.read(drive / name)["passed"]
        for name in ("SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz"):
            relative = str((drive / "vehicle" / name).relative_to(ROOT))
            assert inherited.setdefault(relative, index[relative]) == index[relative]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, input_path, remote, owner = (OUT / name for name in ("QUEUE.once", "INPUTS.json", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    record.save(input_path, record.transport.encoded(available))
    sources.extend((once, input_path))
    freeze(base, record, sources, "Freeze original east refusal and post-brake roots for the fixed-proposal test", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 480)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, owner, console])
    binder.bound_git(base, result if result.is_file() else result.with_name("FAILURE.json"), receipt)
    assert result.is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
