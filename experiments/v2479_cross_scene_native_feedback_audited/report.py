"""Publish an evidence-bound two-scene long commitment contrast."""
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
OUT = RUNS / HERE.name
WAVE = "phase-v2479-cross-scene-native-feedback-audited"
PHYSICAL = RUNS / "v2475_b_native_feedback_live"
SUPPLEMENT = RUNS / "v2478_b_native_feedback_audit_closure"
CASE = "visible_crossing_B"
ARMS = ("rpp", "dwa", "mppi")
PAPER = ROOT / "docs/PHASE_CROSS_SCENE_NATIVE_FEEDBACK_20261206.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def wait_for_evidence():
    marker = SUPPLEMENT / "QUEUE_EXIT"
    end = time.monotonic() + 3270
    while not marker.is_file():
        assert time.monotonic() < end
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2478-b-native-feedback-audit-closure"]).returncode == 0
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(SUPPLEMENT)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_for_evidence()
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Audited dynamic native feedback and long commitments across the A1 and B development crossings."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, HERE / "report.py"]

    def bind(path, tag, read=True):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path) if read else None

    a = bind(RUNS / "v2473_a_native_feedback_paper_table/drive/RESULT.json",
             "phase-v2473-a-native-feedback-paper-table-readout")["physical_rows"]
    b = bind(PHYSICAL / "SUMMARY/drive/RESULT.json",
             "phase-v2475-b-native-feedback-live-summary")
    physical = b["archived_long_comparator"]
    assert physical["development_pose_arrival"] and physical["stop_native"] == 2200
    comparison = {"A1": a, "B": {}}
    a["Full-stop-aware long commitment"]["original_classification"] = "technical_censor"
    supplemental = bind(SUPPLEMENT / "drive/RESULT.json", "phase-v2478-b-native-feedback-audit-closure-readout")
    assert supplemental["passed"] and supplemental["new_physical_steps"] == 0
    for arm in ARMS:
        ledger = b["native_arms"][arm]
        row = supplemental["arms"][arm]
        assert ledger["classification"] == row["original_classification"] == "technical_censor"
        assert ledger["actual_native"] == row["native"] and row["first_prefix_native"] == 3045
        drive = PHYSICAL / b["condition"] / CASE / arm / "drive"
        tag = f"phase-v2475-b-native-feedback-live-{arm}-physical"
        for file in ("REPLAY.json", "INDEPENDENT_AUDIT.json"):
            assert bind(drive / file, tag)["passed"]
        comparison["B"][arm.upper()] = {
            "classification": row["recovered_physical_classification"],
            "original_classification": ledger["classification"], "actual_native": row["native"],
            "physical_control_steps_after_shared_prefix": row["normal"] - row["first_prefix_native"],
            "stop_steps": row["full_stop"], "terminal_distance_m": row["final_distance_m"],
        }

    comparator = RUNS / "v2407_joint_crossing_pairs/minus30" / CASE / "DENSE/drive"
    assert bind(comparator / "RESULT.json", "phase-v2407-joint-crossing-pairs-minus30-dense") == physical
    comparison["B"]["Full-stop-aware long commitment"] = {
        "classification": "arrival", "actual_native": physical["actual_native"],
        "physical_control_steps_after_shared_prefix": physical["normal_native"] - 3045,
        "stop_steps": physical["stop_native"], "terminal_distance_m": physical["goal_distance_m"],
    }

    with PAPER.open("x") as stream:
        print("# Native dynamic feedback and commitment at two measured crossings\n", file=stream)
        print("A1 uses the +1 s condition and seed 10060106. B uses the −0.30 m/+4 s joint perturbation "
              "and seed 10060104. The first 4,000 measured native steps in A1 and the first 3,045 in B "
              "are identical within each site for the completed physical comparisons, including full "
              "state, controls, contacts and the measured lidar packet. The public route and causal actor "
              "forecast are shared within each paired comparison. RPP, DWA and MPPI recalculate "
              "native commands at five-step cadence. Each command and the action of the long-commitment "
              "policy face the same complete 2,200-step braking and original clearance requirements.\n",
              file=stream)
        print("| Crossing | Policy | Audited physical outcome | Original technical censor | Actual native steps | Normal steps after common root | Stop steps | Terminal distance (m) |",
              "| --- | --- | --- | --- | ---: | ---: | ---: | ---: |", sep="\n", file=stream)
        for scene, rows in comparison.items():
            for policy, row in rows.items():
                outcome = row["classification"].replace("_", " ")
                distance = row.get("terminal_distance_m")
                metres = "—" if distance is None else f"{distance:.6f}"
                fields = (row.get("actual_native", row.get("physical_native")), row.get("physical_control_steps_after_shared_prefix"),
                          row.get("stop_steps"))
                slots = [f"{item:,}" if item is not None else "—" for item in fields]
                original = "yes" if row.get("original_classification") == "technical_censor" else "—"
                print(f"| {scene} | {policy} | {outcome} | {original} | " + " | ".join(slots) + f" | {metres} |", file=stream)
        print("\nThe A1 long-commitment technical censor remains in the original ledger. Its independent "
              "saved-record supplement established the physical endpoint. The B comparator comes from "
              "the prior fully recorded experiment, while the three B feedback assignments were registered "
              "and executed prospectively. Both cases were selected from previously studied development "
              "scenarios. Each certified continued action uses its own causal packet history, and the "
              "fixed envelope covers only its planned finite time range. The comparisons inform the "
              "mechanism of pre-certified commitment in these crossings. Formal denominators remain unchanged.",
              file=stream)
    (OUT / "drive").mkdir()
    record.save(OUT / "drive/RESULT.json", record.transport.encoded({
        "passed": True, "development_scenes": comparison, "new_physical_steps": 0, "new_formal_tasks": 0,
    }))
    helper.publish(base, "readout", OUT, [*source, PAPER])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
