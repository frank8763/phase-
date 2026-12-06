"""Use remotely verified stationary records for both departure forecasts."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS, EXP = ROOT/"runs", ROOT/"experiments"
OUT = RUNS/HERE.name
PRIOR = RUNS/"v2526_heldout_dynamic_reference_departure"
WAVE = "phase-v2531-heldout-dynamic-steering-gate"
PRIOR_WAVE = "phase-v2526-heldout-dynamic-reference-departure"
STATIC = RUNS/"v2514_heldout_static_four_methods"
STATIC_REFERENCE = STATIC/"south_offset_gate/REFERENCE/drive"
FORECAST = RUNS/"v2528_heldout_dynamic_departure_forecast"
CONDS = ("near_wall_at_start", "away_from_wall_at_start")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify_closed = load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PRIOR, FORECAST):
        assert (scope/"QUEUE.once").is_file()
        verify_closed(scope)
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    binding = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    overall = PRIOR/"SUMMARY/drive/RESULT.json"
    summary_receipt = helper.receipt(PRIOR_WAVE+"-summary")
    binding.bound_git(base, overall, summary_receipt)
    status = base.read(overall)["conditions"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    source = [overall, summary_receipt, *(HERE/name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "steering_certificate.py"))]
    source.extend(EXP/name for name in (
        "v2390_dense_causal_prospective/run.py", "v2315_adaptive_crossing/adaptive.py",
        "v2331_dynamic_axis_ablation/gates.py", "v2352_online_entry_trace_validation/screen.py",
        "v2385_shifted_certificates_attribution/screen.py", "v2300_crossing_observability/analyze.py",
    ))
    forecast_result = FORECAST/"drive/RESULT.json"
    forecast_receipt = helper.receipt("phase-v2528-heldout-dynamic-departure-forecast-readout")
    binding.bound_git(base, forecast_result, forecast_receipt)
    static_receipt = helper.receipt("phase-v2514-heldout-static-four-methods-south-offset-gate-reference")
    binding.bound_git(base, STATIC_REFERENCE/"RESULT.json", static_receipt)
    assert base.read(STATIC_REFERENCE/"RESULT.json")["development_pose_arrival"]
    build = STATIC/"BUILD.json"
    binary = ROOT/base.read(build)["binary_path"]
    assert binding.digest(record, binary) == base.read(build)["binary_sha256"]
    source.extend((forecast_result, forecast_receipt, static_receipt,
                   STATIC_REFERENCE/"RESULT.json", build, binary,
                   EXP/"v2326_global_static_bound_allocator/run_fixed.py",
                   EXP/"v1044_curvature_speed_prediction/model.py",
                   EXP/"v2370_b_phase_reference_geometry/screen.py",
                   EXP/"v2305_crossing_brake/screen.py"))
    decisions = STATIC_REFERENCE/"DECISIONS.jsonl"
    index = indexer.indexed_members(base, static_receipt, token)
    reference_path = str(decisions.relative_to(ROOT))
    assert binding.digest(record, decisions) == index[reference_path]
    raws = {reference_path: index[reference_path]}
    for key in CONDS:
        state = status[key]
        if state["classification"] != "stationary_observation_complete":
            continue
        receipt = helper.receipt(PRIOR_WAVE+"-"+key.replace("_", "-"))
        assert state["release_id"] == base.read(receipt)["release_id"]
        source.append(receipt)
        drive = PRIOR/key/"drive"
        for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"):
            path = drive/(name+".json")
            binding.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
            source.append(path)
        index = indexer.indexed_members(base, receipt, token)
        for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz"):
            path = drive/"vehicle"/name
            relative = str(path.relative_to(ROOT))
            assert binding.digest(record, path) == index[relative], relative
            raws[relative] = index[relative]
    once = OUT/"QUEUE.once"
    with once.open("x") as f:
        f.write(datetime.now(timezone.utc).isoformat()+"\n")
    source.append(once)
    remote = OUT/"SOURCE_READBACK.json"
    freeze(base, record, source, "Freeze held-out steering certificates with causal actor envelopes", remote, raws)
    gate,saved = ROOT/"REVIEW_PENDING", OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        log = helper.invoke(base, "both-phases", "screen", 480)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner = OUT/"OWNED_CHILD"
    receipt = helper.publish(base, "readout", OUT, [*source, remote, log, *([owner] if owner.is_file() else [])])
    binding.bound_git(base, OUT/"drive/RESULT.json", receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
