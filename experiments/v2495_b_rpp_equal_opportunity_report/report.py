"""Report whether RPP benefits from the same commitment opportunity."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2495-b-rpp-equal-opportunity-report"
ARM = RUNS / "v2494_b_rpp_long_opportunity"
ARM_WAVE = "phase-v2494-b-rpp-long-opportunity"
ORIGINAL = RUNS / "v2485_b_opposite_native_feedback"
ORIGINAL_WAVE = "phase-v2485-b-opposite-native-feedback"
PAPER = ROOT / "docs/PHASE_B_RPP_EQUAL_COMMITMENT_20261206.md"
AUDITS = ("PAIR_ENTRY_AUDIT", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT", "REPLAY")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def outcome(row):
    steps = row.get("actual_native")
    stop = row.get("normal_native")
    distance = row.get("terminal_distance_m")
    return (row["classification"].replace("_", " ").capitalize(),
            "—" if steps is None else f"{steps:,}",
            "—" if stop is None else f"{steps-stop:,}",
            "—" if distance is None else f"{distance:.6f}",
            row.get("release_id", "—"))


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 3420
    marker = ARM / "QUEUE_EXIT"
    while not marker.is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", ARM_WAVE]).returncode == 0
        time.sleep(8)
    assert marker.read_text().strip() == "0"
    if (ARM / "OWNED_CHILD").is_file():
        load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(ARM)

    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "RPP with a shared long-commitment opportunity in the measured B crossing."
        return api(route, value=value)

    base.transport_api = record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, HERE / "report.py"]

    def bind(path, tag, *, read=True):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path) if read else path

    def read_arm(root, tag):
        drive = root / "plus30/visible_crossing_B/rpp/drive"
        terminal = bind(drive / "RESULT.json", tag)
        audits = {name: bind(drive / f"{name}.json", tag) for name in AUDITS}
        assert all(report["passed"] for report in audits.values())
        assert audits["PAIR_ENTRY_AUDIT"]["same_measured_prefix_native"] == 3875
        assert terminal["stop_native"] == 2200 and terminal["full_stop_complete"] and terminal["bad_contacts"] == 0
        path = bind(drive / "NATIVE_DECISIONS.jsonl", tag, read=False)
        return terminal, [json.loads(line) for line in path.read_text().splitlines()]

    report = bind(ARM / "SUMMARY/drive/RESULT.json", ARM_WAVE + "-summary")
    after = report["rpp_long_opportunity"]
    before = bind(ORIGINAL / "SUMMARY/drive/RESULT.json", ORIGINAL_WAVE + "-summary")["native_arms"]["rpp"]
    _, prior = read_arm(ORIGINAL, ORIGINAL_WAVE + "-rpp-physical")
    fixed = bind(RUNS / "v2493_b_controlled_commitment_paper/drive/RESULT.json",
                 "phase-v2493-b-controlled-commitment-paper-readout")
    original_command = next(row for row in prior if row["type"] == "APPLY")
    same_request = None
    long_choice = None
    if after["classification"] not in ("technical_censor", "unexecuted"):
        _, events = read_arm(ARM, ARM_WAVE + "-rpp-physical")
        candidate = next((row for row in events if row["type"] in ("APPLY", "REFUSE")), None)
        long_choice = next((row for row in events if row["type"] == "APPLY"), None)
        if candidate is not None:
            keys = ("native", "command", "request_sha256", "costmap_sha256")
            same_request = all(candidate[key] == original_command[key] for key in keys)

    with PAPER.open("x") as stream:
        print("# RPP with the shared commitment opportunity\n", file=stream)
        print("The prospective long-action arm makes a fresh RPP request at the same measured "
              "B +0.30 m/−4 s root and uses the same certified duration choices as the "
              "dense causal comparator. The two choices are 1,600 and 2,100 forward steps, "
              "each with complete 2,200-step braking, the original predicted clearance floor "
              "and the original terminal pose bounds.\n", file=stream)
        print("| Policy with RPP | Outcome | Actual steps | Braking steps | Final distance (m) | Verified Release |",
              "| --- | --- | ---: | ---: | ---: | ---: |", sep="\n", file=stream)
        for name, row in (("Five-step feedback", before), ("Certified long-action bank", after)):
            label, steps, braking, distance, release = outcome(row)
            print(f"| {name} | {label} | {steps} | {braking} | {distance} | {release} |", file=stream)
        if same_request is not None:
            print(f"\nEquality of the first measured solver request, costmap and command across "
                  f"the two verified RPP arms: {'confirmed' if same_request else 'failed'}.", file=stream)
        if long_choice is not None:
            proof = long_choice["certificate"]
            print(f"\nThe live RPP proposal passed the {proof['pulse_native']:,}-step gate with "
                  f"{proof['actor_m']:.6f} m predicted actor clearance and "
                  f"{proof['predicted_goal_distance_m']:.6f} m predicted terminal distance.", file=stream)
        if after["classification"] == "arrival":
            print("\nProviding the commitment opportunity let a native baseline reach the target in this "
                  "condition. The gain can transfer to another controller. The fixed-command contrast "
                  "tests commitment length separately from selection of the native command.", file=stream)
        print("\nDWA and MPPI were screened with the same duration bank on their measured saved proposal. "
              "Neither proposal qualified for a new long-action physical assignment. Their existing "
              "five-step physical results remain separately reported. This is a development condition "
              "in a declared actor class. Formal comparison counts are unchanged.", file=stream)

    (OUT / "drive").mkdir()
    result = OUT / "drive/RESULT.json"
    record.save(result, record.transport.encoded({
        "passed": True, "before": before, "after": after, "same_first_rpp_request_and_output": same_request,
        "native_long_choice": long_choice, "fixed_command_audit": fixed,
        "new_physical_steps_from_report": 0, "new_formal_tasks": 0,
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
