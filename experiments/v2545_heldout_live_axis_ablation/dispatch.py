"""Run the two admitted physical observer arms and certify their archives."""
from datetime import datetime, timezone
import os
import subprocess
import time

from pathlib import Path
import importlib.util

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2522_heldout_dynamic_zero_admission"
WAVE = "phase-v2545-heldout-live-axis-ablation"
CONDS = ("near_wall_at_start", "away_from_wall_at_start")
STATIONARY = RUNS/"v2526_heldout_dynamic_reference_departure"
STATIONARY_WAVE = "phase-v2526-heldout-dynamic-reference-departure"
STEERING = RUNS/"v2531_heldout_dynamic_steering_gate"
STEERING_WAVE = "phase-v2531-heldout-dynamic-steering-gate"
LIVE=RUNS/"v2532_heldout_dynamic_live_reference"
RECOVERY=RUNS/"v2533_heldout_dynamic_reference_audit_recovery"
GEOMETRY=RUNS/"v2544_heldout_vertical_actor_geometry"
STATIC = RUNS/"v2514_heldout_static_four_methods"


def load(path,name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+1030
    while not (GEOMETRY/"QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2544-heldout-vertical-actor-geometry.service"]).returncode == 0
        time.sleep(3)
    verify_closed = load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for parent in (PRIOR, STATIONARY, STEERING, LIVE, RECOVERY):
        assert (parent/"QUEUE.once").is_file()
        verify_closed(parent)
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    bind = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    indexer = load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    prior_tag = "phase-v2522-heldout-dynamic-zero-admission"
    summary = PRIOR/"SUMMARY/drive/RESULT.json"
    summary_receipt = helper.receipt(prior_tag+"-summary")
    bind.bound_git(base, summary, summary_receipt)
    states = base.read(summary)["conditions"]
    assert set(states) == set(CONDS)
    first = STATIONARY/"SUMMARY/drive/RESULT.json"
    first_receipt = helper.receipt(STATIONARY_WAVE+"-summary")
    bind.bound_git(base, first, first_receipt)
    for key in CONDS:
        assert base.read(first)["conditions"][key]["classification"] == "stationary_observation_complete"
    steering = STEERING/"drive/RESULT.json"
    steering_receipt = helper.receipt(STEERING_WAVE+"-readout")
    bind.bound_git(base, steering, steering_receipt)
    assert base.read(steering)["passing"]
    prior_audit=RECOVERY/"SUMMARY/drive/RESULT.json"
    audit_receipt=helper.receipt("phase-v2533-heldout-dynamic-reference-audit-recovery-summary")
    bind.bound_git(base,prior_audit,audit_receipt)
    assert all(row["recovered_audit"]["passed"] for row in base.read(prior_audit)["conditions"].values())
    attempt_anchors = [first, first_receipt, steering, steering_receipt, prior_audit, audit_receipt]

    once = OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    source = [once, summary, summary_receipt, *attempt_anchors,

              *(HERE/name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "moving_audit.py", "ablation.py"))]
    source += [EXP/name for name in (
        "v2522_heldout_dynamic_zero_admission/run.py",
        "v2526_heldout_dynamic_reference_departure/stationary_audit.py",
        "v2531_heldout_dynamic_steering_gate/steering_certificate.py",
        "v2390_dense_causal_prospective/run.py", "v2326_global_static_bound_allocator/run_fixed.py",
        "v2305_crossing_brake/screen.py", "v2330_static_terminal_alignment/paired_drive.py",
        "v2532_heldout_dynamic_live_reference/run.py",
        "v2533_heldout_dynamic_reference_audit_recovery/run.py",
        "v2331_dynamic_axis_ablation/gates.py",
        "v2370_b_phase_reference_geometry/screen.py",
        "v2281_strong_common_comparison/qualify_capability.py",
        "v2281_strong_common_comparison/independent_audit.py",
        "v2352_online_entry_trace_validation/screen.py",
        "v2315_adaptive_crossing/audit.py",
        "v2300_crossing_observability/analyze.py",
        "v855_renewal_worker/motion_tracker.py",
        "v858_nav2_verified/vehicle.py",
        "v733_early_low_translation_scan/sensor_model.py",
        "v2385_shifted_certificates_attribution/screen.py",
    )]
    readback = OUT/"SOURCE_READBACK.json"
    raw = {}
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for key, state in states.items():
        if state["qualification"] != "admitted":
            continue
        label = key.replace("_", "-")
        receipt = helper.receipt(f"{prior_tag}-{label}-native-zero")
        assert base.read(receipt)["release_id"] == state["release_id"]
        source.append(receipt)
        folder = PRIOR/key
        result = folder/"REFERENCE/drive/RESULT.json"
        for path in (folder/"TASK.json", folder/"PUBLIC_MAP.json", result):
            bind.bound_git(base, path, receipt)
            source.append(path)
        indexed = indexer.indexed_members(base, receipt, token)
        for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb"):
            path = folder/"REFERENCE/drive/vehicle"/name
            relative = str(path.relative_to(ROOT))
            digest = indexed[relative]
            assert bind.digest(record, path) == digest, relative
            raw[relative] = digest
    for key in CONDS:
        label=key.replace("_","-")
        original=LIVE/key/"drive"
        receipt=helper.receipt("phase-v2532-heldout-dynamic-live-reference-"+label)
        source.append(receipt)
        select=indexer.indexed_members(base,receipt,token)
        for path in (original/"MOVING_CERTIFICATES.jsonl",original/"vehicle/NATIVE_TRACE.npz",
                     original/"vehicle/SENSORS.json.gz",original/"vehicle/BODY_COMMANDS.json"):
            relative=str(path.relative_to(ROOT))
            assert bind.digest(record,path)==select[relative],relative
            raw[relative]=select[relative]
        receipt = helper.receipt(STATIONARY_WAVE+"-"+key.replace("_","-"))
        result = STATIONARY/key/"drive/RESULT.json"
        bind.bound_git(base, result, receipt)
        source.extend((result, receipt))
        index = indexer.indexed_members(base, receipt, token)
        for name in ("NATIVE_TRACE.npz", "SENSORS.json.gz"):
            path = STATIONARY/key/"drive/vehicle"/name
            relative = str(path.relative_to(ROOT))
            assert bind.digest(record, path) == index[relative], relative
            raw[relative] = index[relative]
    build = STATIC/"BUILD.json"
    binary = ROOT/base.read(build)["binary_path"]
    assert bind.digest(record, binary) == base.read(build)["binary_sha256"]
    source.extend((build, binary))
    freeze(base, record, source, "Freeze paired moving axis-memory ablation on both original held-out phases", readback, raw)

    gate, saved = ROOT/"REVIEW_PENDING", OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    receipts = []
    results = {key: {"classification": "unexecuted", "physical_steps": 0} for key in CONDS}
    try:
        for key in CONDS:
            if states[key]["qualification"] != "admitted":
                continue
            label = key.replace("_", "-")
            log = helper.invoke(base, label, "capture", 1500)
            scope = OUT/key
            journal = scope/"drive/MOVING_CERTIFICATES.jsonl"
            extra = [*source, readback, log, OUT/"OWNED_CHILD"]
            pair_file=scope/"drive/MATCHED_AXIS_PAIR.json"
            if pair_file.is_file():
                extra.append(pair_file)
            if journal.is_file():
                extra.append(journal)
            receipt = helper.publish(base, label, scope, extra)
            receipts.append(receipt)
            result_path = scope/"drive/RESULT.json"
            release_id = base.read(receipt)["release_id"]
            if not result_path.is_file():
                failure = base.read(scope/"drive/FAILURE.json")
                results[key] = {"classification": "technical_censor",
                                "physical_steps": failure.get("physical_steps"), "release_id": release_id}
                continue
            for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"):
                path = scope/"drive"/(name+".json")
                bind.bound_git(base, path, receipt)
                assert base.read(path)["passed"]
            bind.bound_git(base,pair_file,receipt)
            results[key]={**base.read(result_path),"release_id":release_id,"pair":base.read(pair_file)}
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)

    total = OUT/"SUMMARY"
    (total/"drive").mkdir(parents=True)
    record.save(total/"drive/RESULT.json", record.transport.encoded({
        "conditions": results, "new_formal_outcomes": 0, "comparison_scope": "held-out matched moving axis-memory ablation",
    }))
    child = OUT/"OWNED_CHILD"
    helper.publish(base, "summary", total, [*source, readback, *receipts,
                   *([child] if child.is_file() else [])])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
