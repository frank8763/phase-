"""Freeze the actual measured stops within the original east departure window."""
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
WAVE = "phase-v2592-vertical-reserved-east-later-control-qualification"
WINDOWS = RUNS / "v2590_vertical_reserved_east_departure_windows"
EARLY = RUNS / "v2589_vertical_reserved_east_control_qualification"
MATCH = RUNS / "v2581_vertical_reserved_west_control_qualification"
RESERVED = RUNS / "v2579_vertical_local_reserve_static_reference"
TRANSFER = RUNS / "v2580_vertical_reserved_route_dynamic_transfer"
REFUGE = RUNS / "v2591_vertical_east_extra_observation"
LATEST = RUNS / "v2573_vertical_west_refuge_departure_geometry"
PRIOR = RUNS / "v2549_vertical_full_stop_reference"
STATIC = RUNS / "v2519_heldout_layout_extension_four_methods"
PATH = RESERVED / "vertical_offset_corridor/REFERENCE/drive"
KEY = "horizontal_east_limit"

# Constants imported by the frozen V2561–V2566 helpers.
BASELINE = RUNS / "v2565_vertical_suffix_control_qualification"
LATER = RUNS / "v2560_vertical_causal_refusal_recovery"
OBSERVATION = RUNS / "v2551_vertical_common_full_stop_departure"
ORACLE = RUNS / "v2546_vertical_phase_departure_windows/drive/RESULT.json"
CHECKPOINTS = ()
PHASES = (KEY, "horizontal_west_limit")
FLOOR, STOP, WAIT_SECONDS = .24353421020226934, 2200, 97


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    deadline = time.monotonic() + 540
    while not (REFUGE / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline, "V2591 has not closed by the launch deadline"
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2591-vertical-east-extra-observation.service"]).returncode == 0
        time.sleep(10)
    for scope in (REFUGE, MATCH, RESERVED, TRANSFER, WINDOWS, EARLY):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    sources.extend(EXP / name for name in (
        "v2561_vertical_causal_departure_windows/run.py", "v2564_vertical_stopped_suffix_windows/run.py",
        "v2565_vertical_suffix_control_qualification/run.py", "v2566_vertical_stop_knot_partitions/run.py",
        "v2326_global_static_bound_allocator/run_fixed.py", "v2352_online_entry_trace_validation/screen.py",
        "v2390_dense_causal_prospective/run.py", "v2547_vertical_dynamic_native_zero/horizontal_axis.py",
        "v2361_crossing_periodic_constraint_tube/tube.py", "v2385_shifted_certificates_attribution/screen.py",
    ))
    raw = {}

    def bind(tag, metadata, vehicle=()):
        receipt = helper.receipt(tag)
        sources.append(receipt)
        for path in metadata:
            binder.bound_git(base, path, receipt)
            sources.append(path)
        if vehicle:
            members = indexer.indexed_members(base, receipt, token)
            for path in vehicle:
                relative = str(path.relative_to(ROOT))
                assert binder.digest(record, path) == members[relative], relative
                raw[relative] = members[relative]

    comparison = MATCH / "drive/RESULT.json"
    bind("phase-v2581-vertical-reserved-west-control-qualification-readout", (comparison,))
    assert [row["actual_stopped_native"] for row in base.read(comparison)["roots"]] == [6915, 7415, 8015]
    windows = WINDOWS / "drive/RESULT.json"
    bind("phase-v2590-vertical-reserved-east-departure-windows-readout", (windows,))
    root, = [row for row in base.read(windows)["roots"] if row["actual_stopped_native"] == 10915]
    assert root["methods"]["periodic_history"]["causal_candidates_verified_for_coverage"] == list(range(8, 23))
    earlier = EARLY / "drive/RESULT.json"
    bind("phase-v2589-vertical-reserved-east-control-qualification-readout", (earlier,))
    assert not any(mode["eligible_for_real_followup"] for row in base.read(earlier)["roots"] for mode in row["modes"].values())
    drive = REFUGE / KEY / "drive"
    proofs = tuple(drive / (name + ".json") for name in (
        "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"))
    bind("phase-v2591-vertical-east-extra-observation-east-observation", proofs,
         tuple(drive / "vehicle" / name for name in (
             "SETUP.json", "NATIVE_TRACE.npz", "SENSORS.json.gz", "INITIAL_STATE.npz", "BODY_COMMANDS.json", "CONTACTS.json.gz")))
    assert all(base.read(path)["passed"] for path in proofs)
    observation = base.read(drive / "RESULT.json")
    assert observation["actual_native"] == 13115 and observation["new_stationary_native"] == 2200
    bind("phase-v2549-vertical-full-stop-reference-horizontal-east-limit-full-stop", (PRIOR / KEY / "TASK.json",))
    summary = RESERVED / "SUMMARY/drive/RESULT.json"
    bind("phase-v2579-vertical-local-reserve-static-reference-summary", (summary,))
    static_result = base.read(summary)
    assert static_result["reference"] == "strict_arrival" and static_result["prediction"] == "admitted"
    bind("phase-v2579-vertical-local-reserve-static-reference-reference",
         (PATH / "RESULT.json", RESERVED / "TASKS.json"), tuple(PATH / "vehicle" / name for name in (
             "SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "BODY_COMMANDS.json")))
    trial = TRANSFER / KEY / "drive"
    trial_metadata = tuple(trial / name for name in ("RESULT.json", "REPLAY.json", "TRAJECTORY_AUDIT.json"))
    bind("phase-v2580-vertical-reserved-route-dynamic-transfer-horizontal-east-limit",
         (*trial_metadata, TRANSFER / KEY / "TASK.json"), tuple(trial / "vehicle" / name for name in (
             "NATIVE_TRACE.npz", "SENSORS.json.gz", "CONTACTS.json.gz", "BODY_COMMANDS.json")))
    assert all(base.read(path)["passed"] for path in trial_metadata)
    build = STATIC / "BUILD.json"
    binary = ROOT / base.read(build)["binary_path"]
    assert binder.digest(record, binary) == base.read(build)["binary_sha256"]
    sources.extend((build, binary))
    assert all(path.is_file() for path in sources)
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze the reserved route at the three measured east window checkpoints",
           remote, raw)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, "east-control", "screen", 1020)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner = OUT / "OWNED_CHILD"
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, *([owner] if owner.is_file() else [])])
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
