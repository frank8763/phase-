"""Bind the saved delayed physical record and archive the completed audit."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2466-a-delayed-observation-audit"
CASE = "visible_crossing_A"
ARMS = ("delayed",)
ANCHOR = RUNS / "v2450_a_bounded_causal_timing_transfer"
PARENT = ANCHOR
PHYSICAL = RUNS / "v2465_a_delayed_observation_pair"
PHYSICAL_CODE = EXP / PHYSICAL.name
CELL = PHYSICAL.parent


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PHYSICAL)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api

    source = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    source += [EXP / name for name in (
        "v2458_a_second_start_audit_recovery/run.py", "v2465_a_delayed_observation_pair/dispatch.py",
        "v2465_a_delayed_observation_pair/run.py", "v2465_a_delayed_observation_pair/continuation.py",
        "v2464_a_delayed_heading_matching/run.py", "v2352_online_entry_trace_validation/screen.py",
        "v2385_shifted_certificates_attribution/screen.py",
    )]
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source.append(once)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    inherited = {}

    def bind(scope, tag, documents, raw):
        receipt = helper.receipt(tag)
        source.append(receipt)
        for path in documents:
            binder.bound_git(base, path, receipt)
            source.append(path)
        index = indexer.indexed_members(base, receipt, token)
        for name in raw:
            path = scope / name
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[relative]
            inherited[relative] = index[relative]

    drive = PHYSICAL / CASE / "NAVIGATE/drive"
    failure = drive / "FAILURE.json"
    assert base.read(failure)["stage"] == "REPLAY_AND_AUDIT"
    assert base.read(failure)["actual_native"] == base.read(failure)["recorded_native"] == 9600
    for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json"):
        assert base.read(drive / name)["passed"]
    bind(drive / "vehicle", "phase-v2465-a-delayed-observation-pair-delayed-physical", [
        *(drive / name for name in ("FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
                                     "ACTIVE_OBSERVATION.jsonl", "CAPABILITY_SUMMARY.json")),
        *(PHYSICAL / name for name in ("PREFLIGHT.json", "CANDIDATE_TASKS.json", "REGISTERED_CERTIFICATES.json",
                                       "delayed-capture.console")),
    ], ["SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "BODY_COMMANDS.json"])
    bind(ANCHOR / CASE / "REFERENCE/drive/vehicle", "phase-v2450-a-bounded-causal-timing-transfer-measurement",
         [], ["SETUP.json", "SENSORS.json.gz", "INITIAL_STATE.npz"])
    active = ANCHOR / "active" / CASE / "NAVIGATE/drive"
    bind(active / "vehicle", "phase-v2450-a-bounded-causal-timing-transfer-active-physical",
         [active / "RESULT.json", active / "ACTIVE_OBSERVATION.jsonl", active / "PAIR_ENTRY_AUDIT.json"],
         ["NATIVE_TRACE.npz"])
    ledger = PHYSICAL / "ASSIGNMENTS.json"
    summary = helper.receipt("phase-v2465-a-delayed-observation-pair-summary")
    binder.bound_git(base, ledger, summary)
    assert base.read(ledger)["classification"] == "technical_censor"
    source.extend([ledger, summary])
    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Bind the delayed-observation arm for causal audit recovery", proof, inherited)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, "saved", "audit", 300)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner = OUT / "OWNED_CHILD"
    receipt = helper.publish(base, "readout", OUT, [*source, proof, console, *([owner] if owner.is_file() else [])])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, receipt)
    assert base.read(result)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
