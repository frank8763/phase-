"""Verify the frozen braking inputs and archive each physical branch once."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2305_crossing_brake"
PARENT = ROOT / "runs/v2299_visible_crossing_reference"
CASES = ("visible_crossing_A", "visible_crossing_B")
CLOSURES = ("RESULT.json", "FAILURE.json", "BRAKE_AUDIT.json", "REPLAY.json",
            "CAPABILITY_SUMMARY.json", "INDEPENDENT_AUDIT.json")
spec = importlib.util.spec_from_file_location(
    "phase_transport", ROOT / "experiments/v2283_rpp_parameter_binding/publish.py")
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)


def read(path):
    return json.loads(path.read_text())


SELECTED = [HERE / name for name in (
    "PROTOCOL.md", "screen.py", "branch.py", "audit.py", "publish.py", "queue.sh",
)] + [OUT / "SCREEN.json", OUT / "INITIAL_SCREEN_FAILURE.console"]
SELECTED += [OUT / f"{case}_SCREEN.jsonl" for case in CASES]
SELECTED += [OUT / f"{case}_BRAKE_PREDICTION.npz" for case in CASES
             if (OUT / f"{case}_BRAKE_PREDICTION.npz").is_file()]
SUPPORT = (
    "experiments/v2300_crossing_observability/analyze.py",
    "experiments/v2301_crossing_motion_class/analyze.py",
    "experiments/v855_renewal_worker/motion_tracker.py",
    "experiments/v855_renewal_worker/union_belief.py",
    "experiments/v855_renewal_worker/range_circle_memory.py",
    "experiments/v855_renewal_worker/multi_circle_memory.py",
    "experiments/v855_renewal_worker/empty_sample_contract.py",
    "experiments/v855_renewal_worker/planner.py",
    "experiments/v1044_curvature_speed_prediction/whole_input.py",
    "experiments/v1044_curvature_speed_prediction/model.py",
    "experiments/v1044_curvature_speed_prediction/PARAMETERS.json",
    "experiments/v1046_retreat_entry_timed_route/whole_input.py",
    "experiments/v1023_dense_input_route/whole_input.py",
    "experiments/v1035_signed_timed_input_source/whole_input.py",
    "experiments/v1035_signed_timed_input_source/signed_control.py",
    "experiments/v993_steering_transient_diagnosis/vehicle_control.py",
    "experiments/v958_hold_steering_contract/vehicle_control.py",
    "experiments/v1067_causal_replan_brake_reserve/kernel.py",
    "experiments/v1003_causal_recovery_execution/predictor.py",
    "runs/v2301_crossing_motion_class/speed_acceleration_visible_crossing_A_FRAMES.jsonl",
    "runs/v2301_crossing_motion_class/speed_acceleration_visible_crossing_B_FRAMES.jsonl",
)


def source():
    assert not (OUT / "SOURCE_READBACK.json").exists()
    screen = read(OUT / "SCREEN.json")
    assert screen["physical_steps"] == 0 and [row["task"] for row in screen["cases"]] == list(CASES)
    for row in screen["cases"]:
        for name, expected in row["source_sha256"].items():
            assert record.transport.sha((ROOT / name).read_bytes()) == expected, name
        if row["selected"] is not None:
            assert row["selected"]["geometry"]["passes"]
            path = OUT / f"{row['task']}_BRAKE_PREDICTION.npz"
            assert record.transport.sha(path.read_bytes()) == row["selected"]["prediction_sha256"]
    reference = read(PARENT / "SOURCE_READBACK.json")
    bound_sources = [ROOT / name for name in (*reference["files"], *SUPPORT)]
    # Confirm independent shared dependencies before staging this experiment.
    for path in bound_sources:
        record.transport.run(["git", "cat-file", "-e", f"HEAD:{path.relative_to(ROOT)}"])
    record.sync(SELECTED, "Freeze Phase crossing brake branches and predicted reserves")
    proof = record.readback(SELECTED + bound_sources)
    record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close(case):
    scope = OUT / case / "BRAKE"
    output = scope / "drive"
    results = [output / name for name in CLOSURES if (output / name).is_file()]
    assert any(path.name in CLOSURES[:2] for path in results)
    receipt = OUT / "SOURCE_READBACK.json"
    record.sync(results + [receipt], f"Record the Phase {case} brake and reobservation branch")
    extras = SELECTED + [receipt] + [path for path in results if path.name == "BRAKE_AUDIT.json"]
    tag = f"phase-v2305-{case.lower().replace('_','-')}-brake-20261205"
    record.archive(scope, tag, extra=extras)


def main():
    assert os.sched_getaffinity(0) == {5}
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="stage", required=True)
    commands.add_parser("source")
    commands.add_parser("close").add_argument("case", choices=CASES)
    args = parser.parse_args()
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.stage == "source":
            source()
        else:
            close(args.case)


if __name__ == "__main__":
    main()
