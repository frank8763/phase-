"""Close the physical comparison across the two A1 observation histories."""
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
WAVE = "phase-v2505-commitment-observation-histories"
PHYSICAL = RUNS / "v2504_a_early_same_command_short"
UNIT = "phase-v2504-a-early-same-command-short"
PAPER = ROOT / "docs/PHASE_COMMITMENT_MULTIPLE_HISTORIES_20261206.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    marker = PHYSICAL / "QUEUE_EXIT"
    until = time.monotonic() + 1500
    while not marker.is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", UNIT]).returncode == 0
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PHYSICAL)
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

    combined = bind(RUNS / "v2503_commitment_mechanism_readout/drive/RESULT.json",
                    "phase-v2503-commitment-mechanism-readout-readout")
    early = bind(PHYSICAL / "SUMMARY/drive/RESULT.json", UNIT + "-summary")
    a_short, a_long = early["same_command_short"], early["matched_early_comparator"]
    early_checked = False
    prefix = None
    if a_short["classification"] not in ("technical_censor", "unexecuted"):
        drive = PHYSICAL / "visible_crossing_A/NAVIGATE/drive"
        tag = UNIT + "-fixed-physical"
        result = bind(drive / "RESULT.json", tag)
        for audit in ("REPLAY", "TRAJECTORY_AUDIT", "INDEPENDENT_AUDIT"):
            assert bind(drive / f"{audit}.json", tag)["passed"]
        pair = bind(drive / "PAIR_ENTRY_AUDIT.json", tag)
        assert pair["passed"] and pair["same_archived_and_live_short_refusal"]
        prefix = pair["same_measured_prefix_native"]
        assert prefix == 4090 and result["stop_native"] == 2200 and result["bad_contacts"] == 0
        early_checked = True
    assert a_long["development_pose_arrival"] and a_long["stop_native"] == 2200

    delayed = combined["a_delayed_short"]
    delayed_long = combined["a_delayed_long"]
    with PAPER.open("x") as stream:
        print("# Stop-aware commitment across measured observation histories\n", file=stream)
        print("The four controlled contrasts use the same forward command and original causal forecast "
              "within each pair. The intervention replaces one longer certified action with repeated "
              "five-step certificates. There is a complete 2,200-step brake in each audited arm.\n", file=stream)
        print("| Condition | Exact common steps | Short outcome | Short distance (m) | Long outcome | Long distance (m) |",
              "| --- | ---: | --- | ---: | --- | ---: |", sep="\n", file=stream)
        for label, rows in combined["b_comparisons"]["conditions"].items():
            before, after = rows[:2]
            print(f"| B {label} | {before['matched_prefix']:,} | {before['classification'].replace('_',' ')} | "
                  f"{before['distance_m']:.6f} | {after['classification']} | {after['distance_m']:.6f} |", file=stream)
        print(f"| A1 delayed +1 s | {combined['a_delayed_exact_prefix_native']:,} | "
              f"{delayed['classification'].replace('_',' ')} | {delayed['terminal_distance_m']:.6f} | "
              f"arrival | {delayed_long['terminal_distance_m']:.6f} |", file=stream)
        distance = a_short.get("terminal_distance_m")
        print(f"| A1 early +1 s | {'—' if prefix is None else format(prefix, ',')} | "
              f"{a_short['classification'].replace('_',' ')} | {'—' if distance is None else format(distance, '.6f')} | "
              f"arrival | {a_long['goal_distance_m']:.6f} |", file=stream)
        print("\nThe two A1 rows use the same environment, actor phase and lidar seed with different measured "
              "observation histories before the matched pose. The two B rows use one seed and opposite actor "
              "perturbations. RPP's own command arrived with access to the shared long-duration bank in both "
              "B conditions. These data support the commitment mechanism in the observed periodic actor "
              "class. The original audit censors stay in their source ledgers and no formal assignment was added.",
              file=stream)

    (OUT / "drive").mkdir()
    result = OUT / "drive/RESULT.json"
    record.save(result, record.transport.encoded({
        "passed": True, "early_comparison_complete": early_checked, "early_matched_native": prefix,
        "early_short": a_short, "early_long": a_long, "existing_comparisons": combined,
        "new_formal_tasks": 0, "new_physical_steps_from_report": 0,
    }))
    publication = helper.publish(base, "readout", OUT, [*source, PAPER])
    binder.bound_git(base, PAPER, publication)
    binder.bound_git(base, result, publication)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
