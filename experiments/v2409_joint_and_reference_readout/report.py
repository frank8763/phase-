"""Read back the joint-crossing outcomes and the complete reference certificate screen."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2409_joint_and_reference_readout"
DYNAMIC = RUNS / "v2407_joint_crossing_pairs"
REFERENCE = RUNS / "v2406_joint_crossing_references"
STATIC = RUNS / "v2408_vertical_reference_certificate"
WAVE = "phase-v2409-joint-reference-readout"
DYN_TAG = "phase-v2407-joint-crossing-pairs"
REF_TAG = "phase-v2406-joint-crossing-references"
STATIC_TAG = "phase-v2408-vertical-reference-certificate"


def load(path):
    obj = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(obj)
    obj.loader.exec_module(module)
    return module


def wait():
    deadline = time.monotonic()+17400
    while not (STATIC / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", STATIC_TAG]).returncode == 0
        time.sleep(10)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for folder in (DYNAMIC, STATIC):
        assert (folder / "QUEUE_EXIT").is_file()
        child = folder / "OWNED_CHILD"
        if not child.is_file():
            continue
        for line in child.read_text().splitlines():
            unit, pid, ticks, previous = line.split()
            path = Path("/proc") / pid / "stat"
            if path.is_file():
                assert boot != previous or path.read_text().rsplit(")",1)[1].split()[19] != ticks, unit


def dynamic_rows(base, bound, proof):
    reference_status = REFERENCE / "ASSIGNMENTS.json"
    reference = proof(reference_status, REF_TAG+"-summary")
    statuses = DYNAMIC / "ASSIGNMENTS.json"
    summary_tag = DYN_TAG+"-summary"
    if bound.receipt(summary_tag).is_file():
        status = proof(statuses, summary_tag)
    else:
        status = base.read(statuses) if statuses.is_file() else {}
    evidence = {}
    for case in ("minus30", "plus30"):
        case_out = DYNAMIC / case
        split = status.get(case, {})
        row = {"case": case, "reference": reference[case],
               "arms": {arm: {"status": split.get(arm, "unexecuted")} for arm in ("LONG", "DENSE")}}
        for arm, item in row["arms"].items():
            drive = case_out / "visible_crossing_B" / arm / "drive"
            result = drive / "RESULT.json"
            tag = f"{DYN_TAG}-{case}-{arm.lower()}"
            if result.is_file() and bound.receipt(tag).is_file():
                obj = proof(result, tag)
                for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"):
                    assert proof(drive / f"{name}.json", tag)["passed"]
                assert obj["full_stop_complete"] and obj["stop_native"] == 2200
                measured = ("arrival" if obj["development_pose_arrival"] else
                            "safety_refusal" if obj["termination"] == "RESERVED_STOP_EXHAUSTED" else "other_nonarrival")
                assert item["status"] in (measured, "technical_censor", "unexecuted")
                item["status"] = measured
                item["actual_native"], item["goal_distance_m"] = obj["actual_native"], obj["goal_distance_m"]
                item["archive"] = base.read(bound.receipt(tag))["release"]
            elif drive.exists():
                item["status"] = "technical_censor"
                if (drive / "FAILURE.json").is_file() and bound.receipt(tag).is_file():
                    proof(drive / "FAILURE.json", tag)
        case_pair = case_out / "PAIR/drive/RESULT.json"
        pair_tag = f"{DYN_TAG}-{case}-pair"
        if case_pair.is_file() and bound.receipt(pair_tag).is_file():
            pair = proof(case_pair, pair_tag)
            assert pair["passed"]
            prefix = pair["shared_prefix"]
            row["same_measured_prefix_native"] = prefix["same_measured_prefix_native"]
            row["first_different_request_native"] = prefix["first_different_request_native"]
            row["pair_archive"] = base.read(bound.receipt(pair_tag))["release"]
            row["certificates"] = pair["certificates"]
        evidence[case] = row
    return evidence


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait()
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    transport = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transport.OUT, transport.HERE, transport.WAVE = OUT, HERE, WAVE
    transport.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    sources = {HERE / "report.py", OUT / "QUEUE.once"}

    def verified(file, tag):
        receipt = helper.receipt(tag)
        transport.bound_git(base, file, receipt)
        sources.update((file, receipt))
        return base.read(file)

    dynamic = dynamic_rows(base, helper, verified)
    static = []
    if (STATIC / "QUEUE_EXIT").read_text().strip() == "0":
        rows = verified(STATIC / "drive/RESULT.json", STATIC_TAG+"-readout")["cases"]
        static = [{name: row[name] for name in (
            "direction", "matched_physical_actuator_rows", "nominal_refusal_count",
            "original_bank_refusal_count", "expanded_grid_refusal_count",
            "first_nominal_refusal", "first_original_bank_refusal", "first_expanded_grid_refusal",
            "minimum_nominal_margin", "terminal_stop", "independent_prediction_witnesses")} for row in rows]
    else:
        sources.add(STATIC / "QUEUE_EXIT")
    final = OUT / "drive/RESULT.json"
    record.save(final, record.transport.encoded({"joint_crossing_cases": dynamic,
                 "vertical_reference_gate_diagnosis": static, "new_formal_assignments": 0}))
    doc = ROOT / "docs/PHASE_JOINT_CROSSING_AND_REFERENCE_DIAGNOSIS_20261206.md"
    labels = {"minus30": "−0.30 m / +4 s", "plus30": "+0.30 m / −4 s"}
    with doc.open("x") as stream:
        print("# Joint dynamic crossings and vertical reference certificate diagnosis\n", file=stream)
        print("The two preregistered B crossings changed position, phase and measurement seed. Each condition retained the same initial state, sensing seed, predictive thresholds and actuator limits across candidates.\n", file=stream)
        print("| Shift | Candidate | Outcome | Physical steps | Terminal distance (m) | Exact shared steps |", file=stream)
        print("| --- | --- | --- | ---: | ---: | ---: |", file=stream)
        for case, row in dynamic.items():
            for arm, info in row["arms"].items():
                duty = "Broad fixed-duration" if arm == "LONG" else "Dense goal-aware"
                distance = f'{info["goal_distance_m"]:.3f}' if "goal_distance_m" in info else "—"
                print(f'| {labels[case]} | {duty} | {info["status"].replace("_", " ")} | {info.get("actual_native", "—")} | {distance} | {row.get("same_measured_prefix_native", "—")} |', file=stream)
        print("\n## Static reference safety certificates\n", file=stream)
        if not static:
            print("The saved reference diagnosis did not close successfully. Its results are pending.\n", file=stream)
        else:
            print("Counts refer to the recorded reference roots. The tested alternatives are prediction results on those fixed states.\n", file=stream)
            print("| Direction | Matched actual controls | Rejected nominal | Rejected original bank | Rejected expanded grid | First expanded-grid rejection (step) |", file=stream)
            print("| --- | ---: | ---: | ---: | ---: | ---: |", file=stream)
            for row in static:
                print(f'| {row["direction"].replace("_full_pose", "").replace("_", " → ")} | {row["matched_physical_actuator_rows"]:,} | {row["nominal_refusal_count"]} | {row["original_bank_refusal_count"]} | {row["expanded_grid_refusal_count"]} | {(row["first_expanded_grid_refusal"] or {}).get("native", "—")} |', file=stream)
        print("\nThe developmental conditions and safety contract define the scope of these findings. These results add no assignments to the formal comparison.", file=stream)
    helper.publish(base, "summary", OUT, [doc, *sorted(sources)])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
