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
WAVE = "phase-v2539-heldout-dynamic-far-fixed-speed"
CONDS = ("away_from_wall_at_start",)
STATIONARY = RUNS/"v2526_heldout_dynamic_reference_departure"
STATIONARY_WAVE = "phase-v2526-heldout-dynamic-reference-departure"
SCREEN = RUNS/"v2536_heldout_dynamic_far_speed_brake"
SCREEN_WAVE = "phase-v2536-heldout-dynamic-far-speed-brake"
SUPPLEMENT = RUNS/"v2537_heldout_refresh_audit_recovery"
SUPPLEMENT_WAVE = "phase-v2537-heldout-refresh-audit-recovery"
LIVE = RUNS/"v2532_heldout_dynamic_live_reference"
LIVE_WAVE = "phase-v2532-heldout-dynamic-live-reference"
STATIC = RUNS/"v2514_heldout_static_four_methods"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+1300
    while not (SUPPLEMENT/"QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", SUPPLEMENT_WAVE+".service"]).returncode == 0
        time.sleep(3)
    verify_closed = load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for parent in (PRIOR, STATIONARY, LIVE, SCREEN, SUPPLEMENT):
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
    assert all(states[key]["qualification"] == "admitted" for key in CONDS)
    first = STATIONARY/"SUMMARY/drive/RESULT.json"
    first_receipt = helper.receipt(STATIONARY_WAVE+"-summary")
    bind.bound_git(base, first, first_receipt)
    for key in CONDS:
        assert base.read(first)["conditions"][key]["classification"] == "stationary_observation_complete"
    screen = SCREEN/"drive/RESULT.json"
    screen_receipt = helper.receipt(SCREEN_WAVE+"-readout")
    bind.bound_git(base,screen,screen_receipt)
    screened = base.read(screen)["conditions"]
    support=SUPPLEMENT/"drive/RESULT.json"
    support_receipt=helper.receipt(SUPPLEMENT_WAVE+"-readout")
    bind.bound_git(base,support,support_receipt)
    assert base.read(support)["passed"]
    attempt_anchors = [first, first_receipt, screen, screen_receipt, support, support_receipt]

    def eligible(key):
        return any(case["qualifies"] and case["request"][0] == .06 for case in screened[key]["speed_comparison"])

    previous=RUNS/"v2538_heldout_dynamic_far_live_speed_bank"
    assert (previous/"QUEUE.once").is_file() and (previous/"QUEUE_EXIT").read_text().strip()=="1"
    assert not (previous/"OWNED_CHILD").exists()
    assert not (previous/"SOURCE_READBACK.json").exists()
    assert all(eligible(key) for key in CONDS)

    once = OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    source = [once, summary, summary_receipt, *attempt_anchors,
              OUT/"V2538_NO_PHYSICAL.console",
              *(previous/name for name in ("QUEUE.once","QUEUE_EXIT","PREQUEUE.console","PREQUEUE_STOP")),
              EXP/"v2538_heldout_dynamic_far_live_speed_bank/dispatch.py",
              EXP/"v2538_heldout_dynamic_far_live_speed_bank/PROTOCOL.md",

              *(HERE/name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "moving_audit.py", "speed_bank.py"))]
    source += [EXP/name for name in (
        "v2522_heldout_dynamic_zero_admission/run.py",
        "v2526_heldout_dynamic_reference_departure/stationary_audit.py",
        "v2531_heldout_dynamic_steering_gate/steering_certificate.py",
        "v2390_dense_causal_prospective/run.py", "v2326_global_static_bound_allocator/run_fixed.py",
        "v2305_crossing_brake/screen.py", "v2330_static_terminal_alignment/paired_drive.py",
        "v2532_heldout_dynamic_live_reference/run.py",
        "v2533_heldout_dynamic_reference_audit_recovery/run.py",
        "v2536_heldout_dynamic_far_speed_brake/run.py",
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
    for key in CONDS:
        state = states[key]
        if state["qualification"] != "admitted" or not eligible(key):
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
        if not eligible(key):
            continue
        label = key.replace("_","-")
        old_archive=helper.receipt(LIVE_WAVE+"-"+label)
        source.append(old_archive)
        old_trace=LIVE/key/"drive/vehicle"
        old_index=indexer.indexed_members(base,old_archive,token)
        for name in ("NATIVE_TRACE.npz","SENSORS.json.gz"):
            path=old_trace/name
            relative=str(path.relative_to(ROOT))
            assert bind.digest(record,path)==old_index[relative]
            raw[relative]=old_index[relative]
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
    freeze(base, record, source, "Freeze a fixed post-refusal speed on the retained far-phase trajectory", readback, raw)

    gate, saved = ROOT/"REVIEW_PENDING", OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    receipts = []
    results = {key: {"classification": "unexecuted", "physical_steps": 0} for key in CONDS}
    try:
        for key in CONDS:
            if states[key]["qualification"] != "admitted" or not eligible(key):
                continue
            label = key.replace("_", "-")
            log = helper.invoke(base, label, "capture", 1500)
            scope = OUT/key
            journal = scope/"drive/MOVING_CERTIFICATES.jsonl"
            extra = [*source, readback, log, OUT/"OWNED_CHILD"]
            for name in ("PREFIX_DELTA.json",):
                file=scope/"drive"/name
                if file.is_file():
                    extra.append(file)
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
            delta=scope/"drive/PREFIX_DELTA.json"
            bind.bound_git(base,delta,receipt)
            results[key]={**base.read(result_path),"release_id":release_id,**base.read(delta)}
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)

    total = OUT/"SUMMARY"
    (total/"drive").mkdir(parents=True)
    record.save(total/"drive/RESULT.json", record.transport.encoded({
        "conditions": results, "new_formal_outcomes": 0, "comparison_scope": "held-out fixed post-refusal speed on far phase",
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
