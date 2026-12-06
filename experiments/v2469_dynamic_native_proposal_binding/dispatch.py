"""Bind same-root dynamic inputs and dispatch one bounded controller screen."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2469-dynamic-native-proposal-binding"
CASE = "visible_crossing_A"
ARMS = ("early", "delayed")
PARENT = RUNS / "v2450_a_bounded_causal_timing_transfer"
FROZEN = RUNS / "v2411_static_tracking_reserve_trial"
ROOTS = {
    "early": (PARENT / "active", "phase-v2450-a-bounded-causal-timing-transfer-active-physical"),
    "delayed": (RUNS / "v2465_a_delayed_observation_pair",
                "phase-v2465-a-delayed-observation-pair-delayed-physical"),
}


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    failed = RUNS / "v2468_dynamic_native_proposal_screen"
    assert (failed / "QUEUE_EXIT").read_text().strip() == "1"
    assert (failed / "QUEUE.once").is_file() and not (failed / "OWNED_CHILD").exists()
    report = RUNS / "v2467_a_delayed_observation_report"
    assert (report / "QUEUE_EXIT").read_text().strip() == "0"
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
            value["body"] = "Frozen native controller outputs and shared predictions at two verified dynamic roots."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    error = OUT / "ORIGINAL_ENTRY_FAILURE.console"
    logs = subprocess.check_output(["journalctl", "--user-unit=phase-v2468-dynamic-native-proposal-screen.service",
                                    "--no-pager", "-o", "cat"], text=True)
    traceback = logs[logs.rindex("Traceback"):]
    assert "JSONDecodeError: Extra data" in traceback
    record.save(error, traceback.encode())
    source = [once, error, failed / "QUEUE_EXIT", failed / "QUEUE.once",
              EXP / "v2468_dynamic_native_proposal_screen/dispatch.py",
              *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path)

    readout = bind(report / "drive/RESULT.json", "phase-v2467-a-delayed-observation-report-readout")
    assert readout["passed"] and readout["actual_pose_match"]["matched"]
    manifest = FROZEN / "SOURCE_READBACK.json"
    # The source delivery contains the terminal used to bind the later
    # static suite. The certificate Release also binds this exact manifest.
    static = bind(manifest, "phase-v2411-static-tracking-reserve-north-south-full-pose-certificate")
    inherited = dict(static["files"])
    assert all(binder.digest(record, ROOT / path) == value for path, value in inherited.items())
    task = bind(PARENT / "TASKS.json", "phase-v2450-a-bounded-causal-timing-transfer-measurement")
    assert task["tasks"][CASE]["stop_native"] == 2200
    compiler_inputs = [EXP / name for name in (
        "v2281_strong_common_comparison/rpccr_search_v1.cpp",
        "v1046_retreat_entry_timed_route/fast_predict.cpp",
    )]
    binary_id = hashlib.sha256(b"".join(path.read_bytes() for path in compiler_inputs)).hexdigest()[:20]
    binary = RUNS / "v2281_strong_common_comparison/analysis_cache/analytical_cache" / (binary_id + ".so")
    assert binary.is_file()
    source.extend([*compiler_inputs, binary])
    source.extend(EXP / name for name in (
        "v2439_a_causal_paired_navigation/run.py", "v2437_a_causal_full_ray_history/screen.py",
        "v2464_a_delayed_heading_matching/run.py", "v2424_exact_ray_observation_support/rays.py",
        "v2352_online_entry_trace_validation/screen.py", "v2385_shifted_certificates_attribution/screen.py",
    ))
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for directory, tag in ROOTS.values():
        drive = directory / CASE / "NAVIGATE/drive"
        receipt = helper.receipt(tag)
        journal = drive / "ACTIVE_OBSERVATION.jsonl"
        binder.bound_git(base, journal, receipt)
        source.extend((journal, receipt))
        bind(directory / "PREFLIGHT.json", tag)
        index = indexer.indexed_members(base, receipt, token)
        for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "BODY_COMMANDS.json"):
            path = drive / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[relative]
            inherited[relative] = index[relative]
    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze native commands at the same dynamic decision roots", proof, inherited)
    ready, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert ready.read_text().startswith("V2332 alternate dynamic phase closed")
        ready.rename(saved)
    try:
        console = helper.invoke(base, "registered", "screen", 600)
    finally:
        with base.locks():
            assert not ready.exists()
            saved.rename(ready)
    owner = OUT / "OWNED_CHILD"
    closure = helper.publish(base, "readout", OUT, [*source, proof, console, *([owner] if owner.is_file() else [])])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, closure)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
