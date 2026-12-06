"""Run the two registered native dynamic comparisons serially."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2472-a-dwa-mppi-common-dynamic"
CASE = "visible_crossing_A"
ARMS = ("dwa", "mppi")
ROOTS = {}
ANCHOR = RUNS / "v2450_a_bounded_causal_timing_transfer"
PARENT = ANCHOR
DELAYED = RUNS / "v2465_a_delayed_observation_pair"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 2800
    previous = RUNS / "v2469_dynamic_native_proposal_binding"
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(previous)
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
            value["body"] = "DWA and MPPI feedback with the common A1 dynamic gate and full retained stops."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "continuation.py", "audit.py"))]

    def bind(file, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, file, receipt)
        source.extend((file, receipt))
        return base.read(file)

    solver_witness = bind(previous / "drive/RESULT.json", "phase-v2469-dynamic-native-proposal-binding-readout")
    for arm in ARMS:
        proposal = solver_witness["root_results"]["delayed"]["native_proposals"][arm.upper()]
        assert proposal["five_step_common_gate"]["common_safety_prediction_pass"]
    refusal = RUNS / "v2471_a_rpp_refusal_attribution/drive/RESULT.json"
    assert bind(refusal, "phase-v2471-a-rpp-refusal-attribution-readout")["passed"]
    online = RUNS / "v2470_a_rpp_common_dynamic_controller/SUMMARY/drive/RESULT.json"
    assert bind(online, "phase-v2470-a-rpp-common-dynamic-controller-summary")["rpp"]["classification"] == "safety_refusal"
    report = RUNS / "v2466_a_delayed_observation_audit/drive/RESULT.json"
    comparator = bind(report, "phase-v2466-a-delayed-observation-audit-readout")
    assert comparator["passed"] and comparator["delayed_arm"]["recovered_physical_classification"] == "arrival"
    archive_tag = "phase-v2465-a-delayed-observation-pair-delayed-physical"
    for name in ("REGISTERED_CERTIFICATES.json", "PREFLIGHT.json", "CANDIDATE_TASKS.json"):
        path = DELAYED / name
        bind(path, archive_tag)
        for arm in ARMS:
            (OUT / arm).mkdir(exist_ok=True)
            target = OUT / arm / name
            record.save(target, path.read_bytes())
            source.append(target)
    measurement = helper.receipt("phase-v2450-a-bounded-causal-timing-transfer-measurement")
    source.append(measurement)
    static_source = RUNS / "v2411_static_tracking_reserve_trial/SOURCE_READBACK.json"
    preserved = bind(static_source, "phase-v2411-static-tracking-reserve-north-south-full-pose-certificate")
    inherited = dict(preserved["files"])
    assert all(binder.digest(record, ROOT / key) == value for key, value in inherited.items())
    schemas = [EXP / name for name in (
        "v2469_dynamic_native_proposal_binding/run.py", "v2464_a_delayed_heading_matching/run.py",
        "v2439_a_causal_paired_navigation/run.py", "v2437_a_causal_full_ray_history/screen.py",
        "v2421_a_active_view_capture/audit.py", "v2352_online_entry_trace_validation/screen.py",
        "v2281_strong_common_comparison/independent_audit.py",
    )]
    source.extend(schemas)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    footprints = [
        (measurement, ANCHOR / CASE / "REFERENCE/drive/vehicle",
         ("SETUP.json", "SENSORS.json.gz", "INITIAL_STATE.npz", "scene_model.mjb")),
        (helper.receipt(archive_tag), DELAYED / CASE / "NAVIGATE/drive/vehicle",
         ("SETUP.json", "SENSORS.json.gz", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "CONTACTS.json.gz")),
    ]
    for receipt, root, names in footprints:
        index = indexer.indexed_members(base, receipt, token)
        for name in names:
            path = root / name
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[relative]
            inherited[relative] = index[relative]
    frozen = OUT / "SOURCE_READBACK.json"
    registry = OUT / "REGISTERED_METHODS.json"
    record.save(registry, record.transport.encoded({"order": list(ARMS), "method_count": len(ARMS)}))
    source.append(registry)
    transfer.git_scope(base, record, source, "Freeze DWA and MPPI at the qualified A1 dynamic root", frozen, inherited)
    for arm in ARMS:
        for name in ("SOURCE_READBACK.json", "ADMISSION_READBACK.json"):
            record.save(OUT / arm / name, frozen.read_bytes())
    states = {arm: {"classification": "unexecuted", "physical_native": 0} for arm in ARMS}
    closures = []

    def invoke(base, arm, stage, seconds):
        assert stage == "capture" and seconds == 720
        return helper.invoke(base, arm, stage, 900)

    def publish(base, label, path, files):
        journal = path / "drive/NATIVE_DECISIONS.jsonl"
        return helper.publish(base, label, path, [*files, *([journal] if journal.is_file() else [])])

    operation = SimpleNamespace(invoke=invoke, publish=publish)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        for arm in ARMS:
            folder = OUT / arm
            outcome = states[arm]
            scope = folder / CASE / "NAVIGATE"
            physical = transfer.arm_result(base, binder, operation, scope, arm,
                [*source, frozen, folder / "SOURCE_READBACK.json", folder / "ADMISSION_READBACK.json"], outcome, deadline)
            if physical:
                closures.append(physical)
            if outcome.get("termination") == "NATIVE_COMMON_FEEDBACK_HORIZON" and outcome["classification"] == "safety_refusal":
                outcome["classification"] = "safe_horizon"
            record.save(folder / "ASSIGNMENT.json", record.transport.encoded(outcome))
            closures.append(folder / "ASSIGNMENT.json")
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "native_arms": states, "matched_delayed_comparator": comparator["delayed_arm"], "new_formal_tasks": 0,
    }))
    owner = OUT / "OWNED_CHILD"
    helper.publish(base, "summary", summary, [*source, OUT / "ASSIGNMENTS.json",
                   *([owner] if owner.is_file() else []), *closures])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
