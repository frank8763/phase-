"""Run the newly certified delayed-observation arm and score actual pose matching."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2465-a-delayed-observation-pair"
CASE = "visible_crossing_A"
ARMS = ("delayed",)
ANCHOR = RUNS / "v2450_a_bounded_causal_timing_transfer"
PARENT = ANCHOR
ANCHOR_WAVE = "phase-v2450-a-bounded-causal-timing-transfer"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def actual_pose(path, tick):
    import math
    import numpy as np
    with np.load(path, allow_pickle=False) as stream:
        assert len(stream["time"]) >= tick
        q = stream["qpos"][tick-1]
        yaw = math.atan2(2*(q[3]*q[6]+q[4]*q[5]), 1-2*(q[5]**2+q[6]**2))
        return [float(q[0]), float(q[1]), yaw]


def main():
    import math
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 1950
    previous = RUNS / "v2464_a_delayed_heading_matching"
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
            value["body"] = "One real A1 delayed-observation arm and comparison at 40 seconds."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    qualification = previous / "drive/RESULT.json"
    qualifier = helper.receipt("phase-v2464-a-delayed-heading-matching-readout")
    binder.bound_git(base, qualification, qualifier)
    saved = base.read(qualification)
    assert saved["passed"] and saved["within_matching_tolerance"] and saved["delayed_command_passes_original_gate"]
    measurement = helper.receipt(ANCHOR_WAVE + "-measurement")
    anchor_arm = helper.receipt(ANCHOR_WAVE + "-active-physical")
    observed = ANCHOR / CASE / "REFERENCE/drive"
    for path in (observed / "RESULT.json", ANCHOR / "TASKS.json"):
        binder.bound_git(base, path, measurement)
    comparator = ANCHOR / "active" / CASE / "NAVIGATE/drive"
    binder.bound_git(base, comparator / "RESULT.json", anchor_arm)
    binder.bound_git(base, comparator / "PAIR_ENTRY_AUDIT.json", anchor_arm)
    assert base.read(comparator / "PAIR_ENTRY_AUDIT.json")["same_initial_state_and_first_packet"]
    measured = base.read(observed / "RESULT.json")
    task = base.read(ANCHOR / "TASKS.json")["tasks"][CASE]
    assert task["seed"] == 10060106 and task["stop_native"] == 2200

    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    registered, tasks, preflight = (OUT / name for name in (
        "REGISTERED_CERTIFICATES.json", "CANDIDATE_TASKS.json", "PREFLIGHT.json"))
    record.save(registered, record.transport.encoded({
        "initial": measured["initial_certificates"]["0"],
        "late": saved["rows"]["stationary"]["1000"]["prediction"],
        "late_yaw_rate_rad_s": saved["fixed_yaw_rate_rad_s"],
    }))
    record.save(tasks, record.transport.encoded({"tasks": {"visible_crossing_B": task}}))
    record.save(preflight, record.transport.encoded({
        "passed": True, "actual_reference_first_packet_sha256": measured["actual_reference_first_packet_sha256"],
    }))
    artifacts = [once, registered, tasks, preflight, qualification, qualifier, measurement, anchor_arm]
    artifacts += [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "continuation.py", "audit.py")]
    artifacts += [EXP / name for name in (
        "v2464_a_delayed_heading_matching/run.py", "v2439_a_causal_paired_navigation/run.py",
        "v2437_a_causal_full_ray_history/screen.py", "v2421_a_active_view_capture/audit.py",
        "v2352_online_entry_trace_validation/screen.py", "v2281_strong_common_comparison/independent_audit.py",
    )]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    index = indexer.indexed_members(base, measurement, token)
    inherited = {}
    for name in ("INITIAL_STATE.npz", "SENSORS.json.gz", "SETUP.json", "scene_model.mjb"):
        path = observed / "vehicle" / name
        relative = str(path.relative_to(ROOT))
        assert binder.digest(record, path) == index[relative]
        inherited[relative] = index[relative]
    frozen = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, artifacts, "Freeze the delayed A1 physical arm at the shared clock", frozen, inherited)
    admission = OUT / "ADMISSION_READBACK.json"
    record.save(admission, frozen.read_bytes())
    new = OUT / CASE / "NAVIGATE"
    outcome = {"classification": "unexecuted", "physical_native": 0}
    gate, prior = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(prior)
    try:
        physical = transfer.arm_result(base, binder, helper, new, "delayed",
                                       [*artifacts, frozen, admission], outcome, deadline)
    finally:
        with base.locks():
            assert not gate.exists()
            prior.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(outcome))
    comparison = None
    if physical and outcome["classification"] not in ("technical_censor", "unexecuted") and outcome["physical_native"] >= 4000:
        new_trace = new / "drive/vehicle/NATIVE_TRACE.npz"
        old_trace = comparator / "vehicle/NATIVE_TRACE.npz"
        for path, receipt in ((new_trace, physical), (old_trace, anchor_arm)):
            names = indexer.indexed_members(base, receipt, token)
            assert binder.digest(record, path) == names[str(path.relative_to(ROOT))]
        x, y = actual_pose(new_trace, 4000), actual_pose(old_trace, 4000)
        distance = math.dist(x[:2], y[:2])
        heading = abs(math.remainder(x[2] - y[2], math.tau))
        comparison = {"actual_delayed": x, "actual_active": y, "distance_m": distance, "heading_rad": heading,
                      "matched": distance <= .04 and heading <= .035}
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "new_arm": outcome, "active_anchor": base.read(comparator / "RESULT.json"),
        "actual_pose_at_shared_4000_native": comparison, "new_formal_tasks": 0,
    }))
    owner = OUT / "OWNED_CHILD"
    helper.publish(base, "summary", summary, [
        *artifacts, OUT / "ASSIGNMENTS.json", *([owner] if owner.is_file() else []),
        *([physical] if physical else []),
    ])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
