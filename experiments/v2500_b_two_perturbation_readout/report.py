"""Publish the two-condition commitment intervention and native RPP transfer."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / HERE.name
WAVE = "phase-v2500-b-two-perturbation-readout"
SHORT = RUNS / "v2499_b_mirrored_short_physical"
SHORT_WAVE = "phase-v2499-b-mirrored-short-physical"
LONG = RUNS / "v2498_b_mirrored_rpp_long"
LONG_WAVE = "phase-v2498-b-mirrored-rpp-long"
PAPER = ROOT / "docs/PHASE_B_COMMITMENT_TWO_PERTURBATIONS_20261206.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def terminal_value(row, method, prefix):
    return {"method": method, "classification": row["classification"], "native": row["actual_native"],
            "distance_m": row.get("terminal_distance_m"), "release_id": row.get("release_id"),
            "normal_native": row.get("normal_native"), "matched_prefix": prefix}


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    marker = SHORT / "QUEUE_EXIT"
    deadline = time.monotonic() + 3750
    while not marker.is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", SHORT_WAVE]).returncode == 0
        time.sleep(8)
    assert marker.read_text().strip() == "0"
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for service in SHORT, LONG:
        if (service / "OWNED_CHILD").is_file():
            verify_closed(service)

    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, HERE / "report.py"]

    def bind(path, tag, *, read=True):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path) if read else path

    plus = bind(RUNS / "v2495_b_rpp_equal_opportunity_report/drive/RESULT.json",
                "phase-v2495-b-rpp-equal-opportunity-report-readout")
    plus_fixed = bind(RUNS / "v2492_b_same_command_short_physical/SUMMARY/drive/RESULT.json",
                      "phase-v2492-b-same-command-short-physical-summary")
    assert plus["same_first_rpp_request_and_output"] and plus["fixed_command_audit"]["paired_physical_contrast"]
    minus_short = bind(SHORT / "SUMMARY/drive/RESULT.json", SHORT_WAVE + "-summary")
    minus_long = bind(LONG / "SUMMARY/drive/RESULT.json", LONG_WAVE + "-summary")
    original = bind(RUNS / "v2478_b_native_feedback_audit_closure/drive/RESULT.json",
                    "phase-v2478-b-native-feedback-audit-closure-readout")["arms"]["rpp"]
    assert original["original_classification"] == "technical_censor"
    minus_fixed = minus_short["same_command_short"]
    minus_rpp = minus_long["rpp_long_opportunity"]
    fixed_prefix, native_match = None, None
    if minus_fixed["classification"] not in ("technical_censor", "unexecuted"):
        audit = bind(SHORT / "minus30/visible_crossing_B/matched/drive/TRAJECTORY_AUDIT.json",
                     SHORT_WAVE + "-matched-physical")
        assert audit["passed"] and audit["same_archived_and_live_short_refusal"]
        fixed_prefix = audit["same_measured_command_prefix_native"]
        assert fixed_prefix == 3095
    if minus_rpp["classification"] not in ("technical_censor", "unexecuted"):
        drive = LONG / "minus30/visible_crossing_B/rpp/drive"
        tag = LONG_WAVE + "-rpp-physical"
        for name in "REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT", "PAIR_ENTRY_AUDIT":
            assert bind(drive / f"{name}.json", tag)["passed"]
        live_log = bind(drive / "NATIVE_DECISIONS.jsonl", tag, read=False)
        prior_log = bind(RUNS / "v2475_b_native_feedback_live/minus30/visible_crossing_B/rpp/drive/NATIVE_DECISIONS.jsonl",
                         "phase-v2475-b-native-feedback-live-rpp-physical", read=False)
        def first_request(path):
            return next((row for line in path.read_text().splitlines()
                         if (row := json.loads(line))["type"] in ("APPLY", "REFUSE")), None)
        new, prior = first_request(live_log), first_request(prior_log)
        keys = ("native", "command", "request_sha256", "costmap_sha256")
        native_match = new is not None and prior is not None and all(new[key] == prior[key] for key in keys)
    assert minus_short["same_command_anchor"] == minus_long["dense_anchor"]
    anchors = {}
    for site, expected in (("plus30", plus_fixed["same_command_anchor"]),
                           ("minus30", minus_short["same_command_anchor"])):
        tag = f"phase-v2407-joint-crossing-pairs-{site}-dense"
        path = RUNS / f"v2407_joint_crossing_pairs/{site}/visible_crossing_B/DENSE/drive/RESULT.json"
        official = bind(path, tag)
        assert official == expected and official["development_pose_arrival"]
        anchors[site] = {"method": "Fixed command, long commitment", "classification": "arrival",
                         "native": official["actual_native"], "distance_m": official["goal_distance_m"],
                         "release_id": base.read(helper.receipt(tag))["release_id"]}
    summaries = {
        "+0.30 m / −4 s": [
            terminal_value(plus_fixed["same_command_short"], "Fixed command, five-step certification", 3900),
            anchors["plus30"],
            terminal_value(plus["before"], "RPP, five-step feedback", 3875),
            terminal_value(plus["after"], "RPP, shared long-duration bank", 3875),
        ],
        "−0.30 m / +4 s": [
            terminal_value(minus_fixed, "Fixed command, five-step certification", fixed_prefix),
            anchors["minus30"],
            {"method": "RPP, five-step feedback", "classification": original["recovered_physical_classification"],
             "native": original["native"], "distance_m": original["final_distance_m"], "release_id": 470781114},
            terminal_value(minus_rpp, "RPP, shared long-duration bank", 3045),
        ],
    }

    with PAPER.open("x") as stream:
        print("# Commitment at two registered B perturbations\n", file=stream)
        print("Both perturbations use lidar seed 10060104 and the same safety, actuator and complete-stop "
              "requirements. The fixed-command intervention preserves the command and changes only its "
              "certification duration. A separate RPP intervention gives the native proposal the same "
              "long-duration bank available to the dense comparator.\n", file=stream)
        print("| Perturbation | Policy | Audited physical outcome | Actual steps | Final distance (m) | Release |",
              "| --- | --- | --- | ---: | ---: | ---: |", sep="\n", file=stream)
        for site, rows in summaries.items():
            for row in rows:
                steps, distance = row["native"], row["distance_m"]
                print(f"| {site} | {row['method']} | {row['classification'].replace('_',' ')} | "
                      f"{'—' if steps is None else format(steps, ',')} | "
                      f"{'—' if distance is None else format(distance, '.6f')} | "
                      f"{row['release_id'] or '—'} |", file=stream)
        print("\nThe archived original −0.30 m RPP arm retains its technical censor from the recorder-clock "
              "comparison. Its saved-record audit established the physical refusal without changing that "
              "original ledger. The +0.30 m RPP comparison confirms an identical initial request, costmap "
              "and command. The corresponding −0.30 m check gives "
              f"{'agreement' if native_match is True else 'no verified equality'}.", file=stream)
        if fixed_prefix is not None and minus_fixed["classification"] == "safety_refusal":
            print(f"\nThe fixed-command physical comparison shares {fixed_prefix:,} exact steps through the "
                  "last common command at −0.30 m. Together with the 3,900-step exact comparison at "
                  "+0.30 m, these are controlled evidence for a longer commitment in this actor class.", file=stream)
        print("\nThe two perturbations share one arena and one lidar seed. They support mechanism comparisons "
              "under the observed conditions. Independent environments and full online RP-CCR method "
              "comparisons remain open. Formal assignment counts are unchanged.", file=stream)

    (OUT / "drive").mkdir()
    result = OUT / "drive/RESULT.json"
    record.save(result, record.transport.encoded({
        "passed": True, "conditions": summaries, "minus_matched_command_prefix": fixed_prefix,
        "minus_same_rpp_first_request": native_match, "new_physical_steps_from_report": 0,
        "new_formal_tasks": 0,
    }))
    receipt = helper.publish(base, "readout", OUT, [*source, PAPER])
    binder.bound_git(base, PAPER, receipt)
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
