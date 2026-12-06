"""Bind and archive the saved V2666 east RPP causal audit recovery."""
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
PRIOR = RUNS / "v2666_vertical_native_forward_physical"
DRIVE = PRIOR / "east-rpp/drive"
WAVE = "phase-v2667-vertical-native-audit-recovery"
ASSETS = ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json",
          "SENSORS.json.gz", "CONTACTS.json.gz")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (PRIOR / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2666-vertical-native-forward-physical.service"]).returncode:
            raise RuntimeError("V2666 has no active owner or terminal state")
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    preceding = "phase-v2666-vertical-native-forward-physical"
    receipt = helper.receipt(f"{preceding}-east-rpp-physical")
    summary_receipt = helper.receipt(f"{preceding}-summary")
    summary = PRIOR / "SUMMARY/drive/RESULT.json"
    binder.bound_git(base, summary, summary_receipt)
    assert base.read(summary)["arms"]["east-rpp"]["classification"] == "technical_censor"
    evidence = [DRIVE / name for name in ("FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
                "CAPABILITY_SUMMARY.json", "NATIVE_REPLIES.jsonl", "TRACKING_BLOCKS.jsonl")]
    old_source = PRIOR / "SOURCE_READBACK.json"
    for path in (*evidence, old_source):
        binder.bound_git(base, path, receipt)
    inherited = dict(base.read(old_source)["files"])
    index = indexer.indexed_members(base, receipt, token)
    for path in (*evidence, *(DRIVE / "vehicle" / name for name in ASSETS)):
        key = str(path.relative_to(ROOT))
        inherited[key] = index[key]
    for path, sha in inherited.items():
        assert binder.digest(record, ROOT / path) == sha, path

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [*(HERE / name for name in ("dispatch.py", "run.py", "PROTOCOL.md")), once,
               receipt, summary_receipt, summary, old_source, *evidence]
    freeze(base, record, sources, "Bind the saved dynamic tape for an audit-only recovery", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "east-rpp", "audit", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    scope = OUT / "recovery"
    drive = scope / "drive"
    audits = [drive / name for name in ("CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json") if (drive / name).is_file()]
    remote_receipt = helper.publish(base, "readout", scope, [*sources, remote, console, OUT / "OWNED_CHILD", *audits])
    for path in (drive / "RESULT.json", *audits):
        binder.bound_git(base, path, remote_receipt)
        assert base.read(path)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
