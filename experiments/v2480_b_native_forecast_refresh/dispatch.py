"""Bind B native refusals and recover exact archived snapshot provenance."""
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
WAVE = "phase-v2480-b-native-forecast-refresh"
CASE = "visible_crossing_B"
SITE = "minus30"
ARMS = ("rpp", "dwa", "mppi")
ROOTS = {}
PARENT = RUNS / "v2407_joint_crossing_pairs"
REGISTERED = PARENT / SITE
REFERENCE = RUNS / "v2406_joint_crossing_references"
DENSE = REGISTERED / CASE / "DENSE/drive"
PHYSICAL = RUNS / "v2475_b_native_feedback_live"
AUDITED = RUNS / "v2478_b_native_feedback_audit_closure"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    report = RUNS / "v2479_cross_scene_native_feedback_audited"
    until = time.monotonic() + 2100
    while not (report / "QUEUE_EXIT").is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2479-cross-scene-native-feedback-audited"]).returncode == 0
        time.sleep(6)
    assert (report / "QUEUE_EXIT").read_text().strip() == "0"
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(AUDITED)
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
            value["body"] = "Offline controlled freshness comparison at the measured B native-feedback refusals."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    receipt = helper.receipt("phase-v2478-b-native-feedback-audit-closure-readout")
    prior = AUDITED / "drive/RESULT.json"
    binder.bound_git(base, prior, receipt)
    assert base.read(prior)["passed"]
    source.extend((prior, receipt))
    inherited = {}
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for arm in ARMS:
        drive = PHYSICAL / SITE / CASE / arm / "drive"
        receipt = helper.receipt(f"phase-v2475-b-native-feedback-live-{arm}-physical")
        source.append(receipt)
        journal = drive / "NATIVE_DECISIONS.jsonl"
        binder.bound_git(base, journal, receipt)
        source.append(journal)
        index = indexer.indexed_members(base, receipt, token)
        paths = [drive / name for name in ("BOOTSTRAP.jsonl", "CAUSAL_DECISIONS.jsonl", "LONG_ATTEMPTS.jsonl", "LONG_CERTIFICATE.json")]
        paths += [drive / "vehicle" / name for name in (
            "SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "BODY_COMMANDS.json")]
        for path in paths:
            key = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[key]
            inherited[key] = index[key]
    held = helper.receipt("phase-v2407-joint-crossing-pairs-minus30-dense")
    source.append(held)
    for name in ("PREFLIGHT.json", "CANDIDATE_TASKS.json"):
        path = REGISTERED / name
        binder.bound_git(base, path, held)
        source.append(path)
    source += [EXP / name for name in (
        "v2476_b_native_preflight_binding/run.py", "v2390_dense_causal_prospective/run.py",
        "v2469_dynamic_native_proposal_binding/run.py", "v2352_online_entry_trace_validation/screen.py",
        "v2385_shifted_certificates_attribution/screen.py",
    )]
    frozen = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the first B native refusal freshness comparison", frozen, inherited)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, "saved", "compare", 350)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner = OUT / "OWNED_CHILD"
    tag = helper.publish(base, "readout", OUT, [*source, frozen, console, *([owner] if owner.is_file() else [])])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, tag)
    assert base.read(result)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
