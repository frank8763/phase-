"""Bind verified stopped tapes and schedule one saved-root solver screen."""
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
SCREEN = RUNS / "v2736_east_saved_postbrake_screen"
SCREEN_WAVE = "phase-v2736-east-saved-postbrake-screen"
WAVE = "phase-v2741-east-stopped-root-replanning"
PRECEDING = ("phase-v2739-supplemental-stationary-references", "phase-v2740-dynamic-claim-reconciliation")
FULL = ("positive-rp-ccr", "negative-rp-ccr")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while any(subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0 for unit in PRECEDING):
        time.sleep(8)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (EAST, SCREEN):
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

    summary, prior_source = (EAST / name for name in ("SUMMARY/drive/RESULT.json", "SOURCE_READBACK.json"))
    summary_receipt = helper.receipt(EAST_WAVE + "-summary")
    summary_index = indexer.indexed_members(base, summary_receipt, token)
    for path in (summary, prior_source):
        proof = binder.bound_git(base, path, summary_receipt)
        name = str(path.relative_to(ROOT))
        assert proof["git_readback"]["files"][name] == summary_index[name]
    diagnostic = SCREEN / "drive/RESULT.json"
    diagnostic_receipt = helper.receipt(SCREEN_WAVE + "-readout")
    binder.bound_git(base, diagnostic, diagnostic_receipt)
    old = base.read(diagnostic)
    assert old["new_physical_steps"] == old["new_proposal_calls"] == 0
    for label in FULL:
        outcome = old["pairs"][label]
        assert outcome["status"] == "screened"
        assert all(not arm["certified_positive_durations"] for arm in outcome["refusal_and_stop"]["after_stop"]["arms"].values())
    ledger = base.read(summary)["arms"]
    inherited = dict(base.read(prior_source)["files"])
    sources = [summary, prior_source, summary_receipt, diagnostic, diagnostic_receipt,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    for label in FULL:
        drive = EAST / label / "drive"
        proof = helper.receipt(f"{EAST_WAVE}-{label}")
        index = indexer.indexed_members(base, proof, token)
        outcome = ledger[label]
        assert outcome["release_id"] == base.read(proof)["release_id"] and outcome["classification"] == "safety_refusal"
        assert outcome["stop_native"] == 2200 and outcome["replay_error"] == 0.
        sources.append(proof)
        for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"):
            path = drive / name
            receipt = binder.bound_git(base, path, proof)
            key = str(path.relative_to(ROOT))
            assert receipt["git_readback"]["files"][key] == index[key] and base.read(path)["passed"]
            sources.append(path)
        for name in ("SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "SENSORS.json.gz", "BODY_COMMANDS.json", "CONTACTS.json.gz"):
            relative = str((drive / "vehicle" / name).relative_to(ROOT))
            assert inherited.setdefault(relative, index[relative]) == index[relative]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Freeze the two audited east stop roots and fresh proposal requests", frozen, inherited)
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
    result = OUT / "drive/RESULT.json"
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console])
    binder.bound_git(base, result if result.is_file() else result.with_name("FAILURE.json"), receipt)
    assert result.is_file() and base.read(result)["new_physical_steps"] == 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
