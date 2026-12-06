"""Bind the physical records and replayed control columns for the B supplement."""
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
WAVE = "phase-v2478-b-native-feedback-audit-closure"
CASE = "visible_crossing_B"
SITE = "minus30"
ARMS = ("rpp", "dwa", "mppi")
ROOTS = {}
PARENT = RUNS / "v2407_joint_crossing_pairs"
REGISTERED = PARENT / SITE
DENSE = REGISTERED / CASE / "DENSE/drive"
PHYSICAL = RUNS / "v2475_b_native_feedback_live"
PHYSICAL_WAVE = "phase-v2475-b-native-feedback-live"
REFERENCE = RUNS / "v2406_joint_crossing_references"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    until = time.monotonic() + 2100
    while not (PHYSICAL / "QUEUE_EXIT").is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", PHYSICAL_WAVE]).returncode == 0
        time.sleep(6)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PHYSICAL)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Supplementary causal audits from the original B feedback recordings."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "prefix_audit.py"))]
    stopped = RUNS / "v2477_cross_scene_native_feedback_report/STOPPED_WAITING"
    if stopped.is_file():
        source.append(stopped)
    ledger = PHYSICAL / "ASSIGNMENTS.json"
    summary = helper.receipt(PHYSICAL_WAVE + "-summary")
    binder.bound_git(base, ledger, summary)
    source.extend((ledger, summary))
    original = base.read(ledger)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    inherited = {}

    def inherit(receipt, paths):
        index = indexer.indexed_members(base, receipt, token)
        for path in paths:
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[relative]
            inherited[relative] = index[relative]

    dense_anchor = helper.receipt("phase-v2407-joint-crossing-pairs-minus30-dense")
    source.append(dense_anchor)
    binder.bound_git(base, DENSE / "RESULT.json", dense_anchor)
    source.append(DENSE / "RESULT.json")
    inherit(dense_anchor, [DENSE / "vehicle" / name for name in (
        "SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "CONTACTS.json.gz")])
    for arm in ARMS:
        receipt = helper.receipt(f"{PHYSICAL_WAVE}-{arm}-physical")
        source.append(receipt)
        drive = PHYSICAL / SITE / CASE / arm / "drive"
        if original[arm]["classification"] != "technical_censor":
            raise RuntimeError(f"{arm} has no technical causal audit to recover")
        for name in ("FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "CAPABILITY_SUMMARY.json", "NATIVE_DECISIONS.jsonl"):
            path = drive / name
            binder.bound_git(base, path, receipt)
            source.append(path)
        assert base.read(drive / "FAILURE.json")["stage"] == "REPLAY_AND_AUDIT"
        assert all(base.read(drive / name)["passed"] for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json"))
        console = PHYSICAL / f"{arm}-capture.console"
        binder.bound_git(base, console, receipt)
        assert 'assert commands[:prefix] == read(reference / "BODY_COMMANDS.json")[:prefix]' in console.read_text()
        source.append(console)
        inherit(receipt, [drive / "vehicle" / name for name in (
            "SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "CONTACTS.json.gz")]
            + [drive / name for name in (
                "BOOTSTRAP.jsonl", "CAUSAL_DECISIONS.jsonl", "LONG_ATTEMPTS.jsonl", "LONG_CERTIFICATE.json", "FEEDBACK_SPANS.jsonl")])
    source.extend(EXP / name for name in (
        "v2475_b_native_feedback_live/run.py", "v2475_b_native_feedback_live/audit.py",
        "v2390_dense_causal_prospective/run.py", "v2469_dynamic_native_proposal_binding/run.py",
        "v2382_shifted_crossing_pairs/run.py", "v2352_online_entry_trace_validation/screen.py",
    ))
    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the original B causal audit inputs", proof, inherited)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, "saved", "audit", 650)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner = OUT / "OWNED_CHILD"
    closure = helper.publish(base, "readout", OUT, [*source, proof, console, *([owner] if owner.is_file() else [])])
    output = OUT / "drive/RESULT.json"
    binder.bound_git(base, output, closure)
    assert base.read(output)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
