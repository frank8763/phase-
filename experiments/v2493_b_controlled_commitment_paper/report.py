"""Publish a controlled dynamic contrast after the physical archive closes."""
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
WAVE = "phase-v2493-b-controlled-commitment-paper"
ARM = RUNS / "v2492_b_same_command_short_physical"
ARM_WAVE = "phase-v2492-b-same-command-short-physical"
PAPER = ROOT / "docs/PHASE_B_SAME_COMMAND_COMMITMENT_20261206.md"
FIGURE = ROOT / "docs/figures/phase_b_same_command_commitment_20261206.png"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 6240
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
            value["body"] = "Paper table and figure for the audited B same-command commitment-length contrast."
        return api(route, value=value)

    base.transport_api = record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, HERE / "report.py", HERE / "plot.py"]

    def bind(path, tag, *, read=True):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path) if read else None

    summary_path = ARM / "SUMMARY/drive/RESULT.json"
    summary = bind(summary_path, ARM_WAVE + "-summary")
    short, long, proof = (summary[key] for key in ("same_command_short", "same_command_anchor", "qualification"))
    assert long == bind(RUNS / "v2407_joint_crossing_pairs/plus30/visible_crossing_B/DENSE/drive/RESULT.json",
                        "phase-v2407-joint-crossing-pairs-plus30-dense")
    release = short.get("release_id")
    matched = None
    if short["classification"] == "safety_refusal":
        drive = ARM / "plus30/visible_crossing_B/matched/drive"
        tag = ARM_WAVE + "-matched-physical"
        terminal = bind(drive / "RESULT.json", tag)
        for name in ("REPLAY", "INDEPENDENT_AUDIT", "PAIR_ENTRY_AUDIT"):
            assert bind(drive / f"{name}.json", tag)["passed"]
        audit = bind(drive / "TRAJECTORY_AUDIT.json", tag)
        assert audit["passed"] and audit["same_archived_and_live_short_refusal"]
        matched = audit["same_measured_command_prefix_native"]
        assert matched == proof["first_short_refusal"]["native"] == terminal["normal_native"]
        assert terminal["stop_native"] == long["stop_native"] == 2200
        assert terminal["full_stop_complete"] and terminal["bad_contacts"] == long["bad_contacts"] == 0
        decisions = drive / "NATIVE_DECISIONS.jsonl"
        bind(decisions, tag, read=False)
        assert not FIGURE.exists()
        conda = Path("/home/linghu/miniconda3/envs/mk_mujoco/bin/python")
        env = {**os.environ, "MPLCONFIGDIR": str(OUT / "mplcache")}
        subprocess.run([str(conda), "-B", str(HERE / "plot.py"), str(summary_path), str(decisions), str(FIGURE)],
                       env=env, timeout=90, check=True)
        assert FIGURE.stat().st_size > 10000
        source.append(FIGURE)

    with PAPER.open("x") as stream:
        print("# Same-command commitment-length ablation at B\n", file=stream)
        print("B uses the registered +0.30 m/−4 s crossing and lidar seed 10060104. "
              "Both arms start from the same measured causal root and request the same forward speed and zero yaw. "
              "The long comparator certifies 2,100 forward steps and the complete brake in one action. "
              "The short arm recertifies five forward steps and the complete brake at every checkpoint, "
              "with the original actor tube and thresholds.\n", file=stream)
        if matched is not None:
            first = proof["first_short_refusal"]["score"]
            print("| Arm | Whole outcome | Actual vehicle steps | Complete brake | Final distance (m) | "
                  "Minimum measured clearance (m) |",
                  "| --- | --- | ---: | ---: | ---: | ---: |", sep="\n", file=stream)
            print(f"| Long commitment | Arrival | {long['actual_native']:,} | 2,200 | "
                  f"{long['goal_distance_m']:.6f} | {long['minimum_actual_clearance_m']:.6f} |", file=stream)
            print(f"| Five-step recertification | Safety refusal | {short['actual_native']:,} | 2,200 | "
                  f"{short['terminal_distance_m']:.6f} | {short['minimum_actual_clearance_m']:.6f} |\n", file=stream)
            print(f"The exact measured prefix extended to {matched:,} native steps, including all common "
                  "forward commands before refusal. Both trajectories passed exact replay, independent "
                  "audits and complete braking with zero bad contacts. At the short arm's first refusal, "
                  f"the predicted actor clearance was {first['actor_m']:.6f} m. The original prediction floor "
                  f"was {proof['long_commitment']['floor_m']:.6f} m. Archive {release} contains the short arm.\n",
                  file=stream)
            print("![Audited timing and prediction margin](figures/phase_b_same_command_commitment_20261206.png)\n",
                  file=stream)
            print("The controlled contrast supports the benefit of certifying a longer action in this crossing. "
                  "Both arms use the same forward command and forecast before their first physical divergence.",
                  file=stream)
        else:
            print(f"The prospective arm ended with the classification {short['classification'].replace('_', ' ')}. "
                  "The archived reconstruction and original long outcome remain available. The available reports "
                  "do not establish a new audited controlled physical contrast.", file=stream)
        print("\n| Native proposal | Duration (steps) | Safely predicted | Terminal pose passed | "
              "Actor bound (m) | Predicted terminal distance (m) |",
              "| --- | ---: | --- | --- | ---: | ---: |", sep="\n", file=stream)
        for method, rows in proof["matched_duration_native_proposals"].items():
            for cell in rows:
                value = cell["score"]
                print(f"| {method.upper()} | {value['action_native']:,} | "
                      f"{'yes' if value['common_safety_prediction_pass'] else 'no'} | "
                      f"{'yes' if value['terminal_pose_prediction_pass'] else 'no'} | "
                      f"{value['actor_m']:.6f} | {value['predicted_goal_distance_m']:.6f} |", file=stream)
        print("\nThe duration bank uses one archived command per native method and zero new vehicle "
              "integration. These scores characterize those commands at the measured root.", file=stream)
        print("\nThis development setting uses a declared periodic actor and one previously studied condition. "
              "A full online RP-CCR comparison across new environments remains open. "
              "The formal assignment count is unchanged.", file=stream)

    (OUT / "drive").mkdir()
    result_path = OUT / "drive/RESULT.json"
    record.save(result_path, record.transport.encoded({
        "passed": True, "paired_physical_contrast": matched is not None,
        "matched_command_prefix_native": matched, "short_classification": short["classification"],
        "new_physical_steps_from_report": 0, "new_formal_tasks": 0,
    }))
    receipt = helper.publish(base, "readout", OUT, [*source, PAPER])
    binder.bound_git(base, PAPER, receipt)
    binder.bound_git(base, result_path, receipt)
    if matched is not None:
        binder.bound_git(base, FIGURE, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
