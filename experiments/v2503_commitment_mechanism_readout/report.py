"""Consolidate the audited fixed-command commitment contrasts across A1 and B."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / HERE.name
WAVE = "phase-v2503-commitment-mechanism-readout"
A_RUN = RUNS / "v2502_a_delayed_same_command_short"
A_WAVE = "phase-v2502-a-delayed-same-command-short"
PAPER = ROOT / "docs/PHASE_COMMITMENT_CONTROLLED_EVIDENCE_20261206.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 2450
    terminal = A_RUN / "QUEUE_EXIT"
    while not terminal.is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", A_WAVE]).returncode == 0
        time.sleep(8)
    assert terminal.read_text().strip() == "0"
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(A_RUN)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record

    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, HERE / "report.py"]

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path)

    b = bind(RUNS / "v2500_b_two_perturbation_readout/drive/RESULT.json",
             "phase-v2500-b-two-perturbation-readout-readout")
    a = bind(A_RUN / "SUMMARY/drive/RESULT.json", A_WAVE + "-summary")
    witness = bind(RUNS / "v2501_a_same_command_transfer/drive/RESULT.json",
                   "phase-v2501-a-same-command-transfer-readout")
    original = a["matched_delayed_comparator"]
    assert original["recovered_physical_classification"] == "arrival" and original["complete_stop_native"] == 2200
    short = a["same_command_short"]
    a_prefix = None
    if short["classification"] not in ("unexecuted", "technical_censor"):
        drive = A_RUN / "visible_crossing_A/NAVIGATE/drive"
        tag = A_WAVE + "-fixed-physical"
        result = bind(drive / "RESULT.json", tag)
        for name in "REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT":
            assert bind(drive / f"{name}.json", tag)["passed"]
        prefix = bind(drive / "PAIR_ENTRY_AUDIT.json", tag)
        assert prefix["passed"] and prefix["same_archived_and_live_short_refusal"]
        a_prefix = prefix["same_measured_prefix_native"]
        assert a_prefix == witness["histories"]["delayed"]["first_short_refusal"]["native"]
        assert a_prefix == 4075 and result["stop_native"] == 2200 and result["bad_contacts"] == 0

    with PAPER.open("x") as stream:
        print("# Controlled evidence for stop-aware commitment\n", file=stream)
        print("The fixed forward intervention preserves the command, measured prefix and causal actor "
              "forecast within each pair. The short policy certifies five forward steps plus the complete "
              "brake at each checkpoint. The long policy certifies one extended forward action and the "
              "same full brake. The physical floor remains 0.15 m and every completed arm brakes for "
              "2,200 native steps.\n", file=stream)
        print("| Scenario | Exact matching physical steps | Short physical outcome | Short final range (m) | "
              "Long physical outcome | Long final range (m) |",
              "| --- | ---: | --- | ---: | --- | ---: |", sep="\n", file=stream)
        for label, rows in b["conditions"].items():
            small, large = rows[:2]
            print(f"| B {label} | {small['matched_prefix']:,} | "
                  f"{small['classification'].replace('_',' ')} | {small['distance_m']:.6f} | "
                  f"{large['classification']} | {large['distance_m']:.6f} |", file=stream)
        distance = short.get("terminal_distance_m")
        print(f"| A1 delayed +1 s | {'—' if a_prefix is None else format(a_prefix, ',')} | "
              f"{short['classification'].replace('_', ' ')} | "
              f"{'—' if distance is None else format(distance, '.6f')} | "
              f"arrival | {original['terminal_distance_m']:.6f} |", file=stream)
        print("\nThe two B settings use one lidar seed and opposite position and phase shifts. RPP also "
              "arrives in both B settings when given the same certified long-duration bank. DWA and MPPI "
              "had no admitted long continuation in the checked fixed-command bank. No formal assignments "
              "were added. The scope is these measured development conditions and the declared actor model.",
              file=stream)
        print("\nThe delayed A1 long comparator retains its original technical classification with a "
              "separate saved-record independent arrival determination. The early A1 recertification "
              "result is computational and uses the archived measurement history.", file=stream)
    (OUT / "drive").mkdir()
    output = OUT / "drive/RESULT.json"
    record.save(output, record.transport.encoded({
        "passed": True, "a_delayed_short": short, "a_delayed_exact_prefix_native": a_prefix,
        "a_delayed_long": original, "b_comparisons": b, "new_physical_steps_from_report": 0,
        "new_formal_tasks": 0,
    }))
    receipt = helper.publish(base, "readout", OUT, [*source, PAPER])
    binder.bound_git(base, PAPER, receipt)
    binder.bound_git(base, output, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
