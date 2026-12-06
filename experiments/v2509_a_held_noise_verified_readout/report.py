"""Recover the held-seed batch summary from its closed physical archives."""
from datetime import datetime, timezone
import gzip
import importlib.util
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2509-a-held-noise-verified-readout"
PARENT = RUNS / "v2506_a_held_noise_seed_transfer"
PARENT_WAVE = "phase-v2506-a-held-noise-seed-transfer"
EARLIER = RUNS / "v2450_a_bounded_causal_timing_transfer"
EARLIER_WAVE = "phase-v2450-a-bounded-causal-timing-transfer"
CASE = "visible_crossing_A"
ARMS = ("stationary", "active")
PAPER = ROOT / "docs/PHASE_A1_HELD_NOISE_SEED_RESULTS_20261206.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path):
    return json.loads(path.read_bytes())


def stream_rows(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert (PARENT / "QUEUE_EXIT").read_text().strip() == "1"
    assert (PARENT / "QUEUE.once").is_file() and not (PARENT / "SUMMARY/drive/RESULT.json").exists()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for row in (PARENT / "OWNED_CHILD").read_text().splitlines():
        unit, pid, ticks, old_boot = row.split()
        proc = Path("/proc") / pid / "stat"
        assert not proc.exists() or old_boot != boot or proc.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit
    assert (ROOT / "REVIEW_PENDING").read_text().startswith("V2332 alternate dynamic phase closed")
    logs = subprocess.check_output(["journalctl", "--user", "-u", PARENT_WAVE, "--no-pager", "-o", "cat"],
                                   text=True)
    failure_lines = [row for row in logs.splitlines()
                     if row.startswith("FileNotFoundError:") and "SUMMARY/drive/RESULT.json" in row]
    failure, = failure_lines

    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = helper.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    failure_path = OUT / "ORIGINAL_SUMMARY_FAILURE.txt"
    record.save(failure_path, (failure + "\n").encode())
    source = [once, HERE / "report.py", failure_path, *(PARENT / name for name in
              ("QUEUE.once", "QUEUE_EXIT", "OWNED_CHILD", "ASSIGNMENTS.json"))]

    def bind(path, tag, *, parse=True):
        receipt = helper.receipt(tag)
        binding.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return read(path) if parse else path

    old_summary = bind(EARLIER / "SUMMARY/drive/RESULT.json", EARLIER_WAVE + "-summary")
    task = bind(PARENT / "TASKS.json", PARENT_WAVE + "-measurement")["tasks"][CASE]
    assert task["seed"] == 10060108 and task["stop_native"] == 2200
    old_task = bind(EARLIER / "TASKS.json", EARLIER_WAVE + "-measurement")["tasks"][CASE]
    assert old_task["seed"] == old_summary["registered_seed"] == 10060106
    assert {k: v for k, v in task.items() if k != "seed"} == {k: v for k, v in old_task.items() if k != "seed"}
    terminal = read(PARENT / "ASSIGNMENTS.json")
    assert set(terminal) == set(ARMS)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    comparisons = {}
    for arm in ARMS:
        paths, digests, checkpoints = [], [], []
        for batch, batch_wave in ((EARLIER, EARLIER_WAVE), (PARENT, PARENT_WAVE)):
            tag = f"{batch_wave}-{arm}-physical"
            drive = batch / arm / CASE / "NAVIGATE/drive"
            actual = bind(drive / "RESULT.json", tag)
            for audit in ("REPLAY", "TRAJECTORY_AUDIT", "INDEPENDENT_AUDIT", "PAIR_ENTRY_AUDIT"):
                assert bind(drive / f"{audit}.json", tag)["passed"]
            outcome = (terminal if batch == PARENT else old_summary["arms"])[arm]
            assert outcome["physical_native"] == actual["actual_native"]
            assert outcome["terminal_distance_m"] == actual["goal_distance_m"]
            assert outcome["release"] == read(helper.receipt(tag))["release_id"]
            assert actual["stop_native"] == 2200 and actual["full_stop_complete"] and actual["bad_contacts"] == 0
            assert outcome["classification"] == ("arrival" if actual["development_pose_arrival"] else "safety_refusal")
            journal = bind(drive / "ACTIVE_OBSERVATION.jsonl", tag, parse=False)
            rows = [row for line in journal.read_text().splitlines() if (row := json.loads(line))["action"] == "FINISH"]
            assert [row["native"] for row in rows] == [3750, 4000]
            checkpoints.append([{"step": row["native"], "used": row["used"],
                                 "actor_bound_m": row["certificate"]["actor_m"]} for row in rows])
            paths.append(drive / "vehicle")
            archive = indexer.indexed_members(base, helper.receipt(tag), token)
            matches = {}
            for name in ("NATIVE_TRACE.npz", "INITIAL_STATE.npz", "SENSORS.json.gz",
                         "BODY_COMMANDS.json", "CONTACTS.json.gz"):
                file = drive / "vehicle" / name
                value = binding.digest(record, file)
                assert value == archive[str(file.relative_to(ROOT))]
                matches[name] = value
            digests.append(matches)
        a, b = paths
        old_frames, new_frames = (stream_rows(path / "SENSORS.json.gz") for path in paths)
        control_a, control_b = (read(path / "BODY_COMMANDS.json") for path in paths)
        comparisons[arm] = {
            "whole_native_trace_bytes_equal": digests[0]["NATIVE_TRACE.npz"] == digests[1]["NATIVE_TRACE.npz"],
            "initial_full_state_bytes_equal": digests[0]["INITIAL_STATE.npz"] == digests[1]["INITIAL_STATE.npz"],
            "recorded_simulated_controls_equal": len(control_a) == len(control_b)
                and all(x[1:] == y[1:] for x, y in zip(control_a, control_b)),
            "contact_rows_equal": stream_rows(a / "CONTACTS.json.gz") == stream_rows(b / "CONTACTS.json.gz"),
            "sensor_frames": [len(old_frames), len(new_frames)],
            "paired_frames_with_different_noisy_ranges": sum(x["ranges"] != y["ranges"]
                                                            for x, y in zip(old_frames, new_frames)),
            "paired_frames_with_different_raw_lidar": sum(x["raw_lidar"] != y["raw_lidar"]
                                                         for x, y in zip(old_frames, new_frames)),
            "certificate_checkpoints": {"10060106": checkpoints[0], "10060108": checkpoints[1]},
            "original_and_held_member_sha256": digests,
        }

    for entry in comparisons.values():
        assert entry["whole_native_trace_bytes_equal"] and entry["initial_full_state_bytes_equal"]
        assert entry["recorded_simulated_controls_equal"] and entry["contact_rows_equal"]
        assert entry["paired_frames_with_different_noisy_ranges"] > 0
    with PAPER.open("x") as stream:
        print("# A1 fixed-policy transfer to lidar seed 10060108\n", file=stream)
        print("The held lidar seed preserves the +1 s actor shift, environment, start, two observation "
              "arms, decision checkpoints and unmodified safety and arrival gates. The two physical "
              "arms completed their full 2,200-step stops, replay and independent audits.\n", file=stream)
        print("| Held-seed arm | Whole outcome | Actual steps | Final distance (m) | Changed noisy lidar frames |",
              "| --- | --- | ---: | ---: | ---: |", sep="\n", file=stream)
        for arm in ARMS:
            row, paired = terminal[arm], comparisons[arm]
            print(f"| {arm.capitalize()} | {row['classification'].replace('_', ' ')} | {row['physical_native']:,} | "
                  f"{row['terminal_distance_m']:.6f} | {paired['paired_frames_with_different_noisy_ranges']:,}"
                  f" / {paired['sensor_frames'][1]:,} |", file=stream)
        print("\nWithin each arm, the earlier and held-seed trajectories contain identical native trace "
              "bytes, initial state, simulated controls and contacts. The noisy sensor frames differ. "
              "The registered decision and physical outcome therefore repeat under a changed noise "
              "realization in the same environment. The original batch summary write failed after "
              "both physical archives verified. This report recovers its summary from those archives "
              "without model integration. No new formal assignment was added.", file=stream)

    output = OUT / "drive"
    output.mkdir()
    result = output / "RESULT.json"
    record.save(result, record.transport.encoded({
        "passed": True, "arms": terminal, "registered_seed": 10060108,
        "registered_phase_offset_s": 1., "source_queue_exit": 1,
        "recovered_original_summary": True, "comparisons": comparisons,
        "new_formal_tasks": 0, "new_physical_steps_from_report": 0,
    }))
    receipt = helper.publish(base, "readout", OUT, [*source, PAPER])
    binding.bound_git(base, result, receipt)
    binding.bound_git(base, PAPER, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
