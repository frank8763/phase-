"""Test preregistered public motion bounds on the same causal range packets."""
import argparse
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2301_crossing_motion_class"
SCORER = ROOT / "experiments/v2300_crossing_observability/analyze.py"
VARIANTS = {"speed": (.08, .04), "speed_acceleration": (.08, .005)}


def main():
    assert os.sched_getaffinity(0) == {4}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", choices=tuple(VARIANTS))
    name = parser.parse_args().variant
    spec = importlib.util.spec_from_file_location("crossing_observability", SCORER)
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)
    import motion_tracker
    import union_belief

    speed, acceleration = VARIANTS[name]
    known = json.loads((scorer.WORKER / "KNOWN_FIELD.json").read_text())
    tasks = json.loads((scorer.CROSSINGS / "TASKS.json").read_text())["tasks"]
    for task in tasks.values():
        actor = task["actor"]
        assert actor["amplitude_m"] * actor["omega_rad_s"] <= speed
        assert actor["amplitude_m"] * actor["omega_rad_s"] ** 2 <= acceleration
    # Both modules use these public constants. Change the values only within
    # this offline process, before constructing any tracker.
    assert motion_tracker.SPEED == union_belief.SPEED == .12
    assert motion_tracker.ACCEL == union_belief.ACCEL == .04
    motion_tracker.SPEED = union_belief.SPEED = speed
    motion_tracker.ACCEL = union_belief.ACCEL = acceleration
    base = json.loads((scorer.OUT / "RESULT.json").read_text())
    results = []
    for previous in base["results"]:
        task_name = previous["task"]
        result = scorer.score_crossing(task_name, known["known_rectangles"], known["known_circles"])
        assert result["scans_sha256"] == previous["scans_sha256"]
        rows = result.pop("rows")
        previous_file = scorer.OUT / f"{task_name}_FRAMES.jsonl"
        previous_rows = [json.loads(line) for line in previous_file.read_text().splitlines()]
        wait_tick = round(tasks[task_name]["oracle_wait_s"] * 100)
        movement = {}
        for label, data in (("original", previous_rows), ("variant", rows)):
            samples = [row["sampled_dynamic_clearance_lower_m"] for row in data
                       if row["native_tick"] >= wait_tick and row["mode"] == "TRACKED"]
            movement[label] = {"checked_frames": len(samples),
                               "lower_bound_pass_frames": sum(sample >= .15 for sample in samples),
                               "minimum_sampled_lower_m": min(samples, default=None)}
        result["reference_movement_phase"] = movement
        result["original_lower_bound_pass_frames"] = previous[
            "future_reference_frames_with_150mm_dynamic_lower_bound"]
        results.append(result)
        with (OUT / f"{name}_{task_name}_FRAMES.jsonl").open("x") as stream:
            for row in rows:
                stream.write(json.dumps(row, allow_nan=False) + "\n")

    with (OUT / f"{name}_RESULT.json").open("x") as stream:
        json.dump({"variant": name, "coordinate_speed_bound_m_s": speed,
                   "coordinate_acceleration_bound_m_s2": acceleration,
                   "physical_steps": 0, "formal_task": False, "results": results},
                  stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
