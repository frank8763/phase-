"""Bind the positive pilot stop and dispatch its saved-state native screen."""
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
PILOT = RUNS / "v2757_certified_speed_selection_pilot"
COMPARISON = RUNS / "v2748_north_offset_dynamic_paired_transfer"
PILOT_WAVE = "phase-v2757-certified-speed-selection-pilot"
WAVE = "phase-v2758-pilot-positive-stopped-root-screen"
LABEL = "positive-rp-ccr"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_limit = time.monotonic() + 16300
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", PILOT_WAVE]).returncode == 0:
        assert time.monotonic() < wait_limit
        time.sleep(8)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(PILOT)
    closed(COMPARISON)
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

    def verify(path, receipt, index):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
        return base.read(path)

    ledger, original_source = (PILOT / name for name in ("SUMMARY/drive/RESULT.json", "SOURCE_READBACK.json"))
    summary_receipt = helper.receipt(PILOT_WAVE + "-summary")
    summary_index = indexer.indexed_members(base, summary_receipt, token)
    state = verify(ledger, summary_receipt, summary_index)["arms"][LABEL]
    inherited = dict(verify(original_source, summary_receipt, summary_index)["files"])
    assert state["classification"] == "safety_refusal" and state["speed_selection"]["speed_candidate_errors"] == 0
    sources.extend((ledger, summary_receipt, original_source))
    parent = PILOT / LABEL / "drive"
    arm_receipt = helper.receipt(PILOT_WAVE + "-" + LABEL)
    arm_index = indexer.indexed_members(base, arm_receipt, token)
    assert state["release_id"] == base.read(arm_receipt)["release_id"]
    for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"):
        path = parent / name
        value = verify(path, arm_receipt, arm_index)
        assert value["passed"]
        if name == "RESULT.json":
            assert value["stop_native"] == 2200 and value["classification"] == "safety_refusal"
        sources.append(path)
    sources.append(arm_receipt)
    for name in ("SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "SENSORS.json.gz", "BODY_COMMANDS.json", "CONTACTS.json.gz"):
        relative = str((parent / "vehicle" / name).relative_to(ROOT))
        assert inherited.setdefault(relative, arm_index[relative]) == arm_index[relative]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Bind the verified positive pilot stopped root for fresh proposals", frozen, inherited)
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
    logs = sorted(OUT.glob(f"{LABEL}/*/PROPOSALS.json")) + sorted(OUT.glob(f"{LABEL}/*/CANDIDATES.jsonl"))
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, *logs])
    if not result.is_file():
        binder.bound_git(base, result.with_name("FAILURE.json"), receipt)
        raise RuntimeError("Saved-root screen failed before writing its result")
    for path in (result, *logs):
        binder.bound_git(base, path, receipt)
    assert base.read(result)["new_physical_steps"] == 0 and len(logs) == 10


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
