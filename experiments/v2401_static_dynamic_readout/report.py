"""Read back the final static assignments and matched duration contrast."""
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
OUT = RUNS / "v2401_static_dynamic_readout"
SHARED = RUNS / "v2400_vertical_common_grid"
DIRS = ("north_south_full_pose", "south_north_full_pose")
METHODS = ("RP-CCR-GUIDED", "RPP", "DWA", "MPPI")
UNIT = "phase-v2400-vertical-common-grid"
WAVE = "phase-v2401-static-dynamic-readout"
ABLAB = RUNS / "v2399_fixed_duration_ablation"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait():
    deadline = time.monotonic()+10800
    while not (SHARED / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", UNIT]).returncode == 0
        time.sleep(10)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    owner = SHARED / "OWNED_CHILD"
    if owner.exists():
        for line in owner.read_text().splitlines():
            unit, pid, ticks, previous_boot = line.split()
            stat = Path("/proc") / pid / "stat"
            if stat.is_file():
                assert previous_boot != boot or stat.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit


def static_rows(base, helper, transport):
    checked = transport.bound_git
    assignments = SHARED / "ASSIGNMENTS.json"
    latest = helper.receipt(f"{UNIT}-summary")
    prior = RUNS / "v2397_vertical_source_continuation/ASSIGNMENTS.json"
    prior_receipt = helper.receipt("phase-v2397-vertical-continuation-summary")
    checked(base, prior, prior_receipt)
    evidence = [prior, prior_receipt]
    if latest.is_file():
        checked(base, assignments, latest)
        states = base.read(assignments)
        evidence += [assignments, latest]
    else:
        states = {route: dict.fromkeys(METHODS, "unexecuted") for route in DIRS}
        evidence += [SHARED / "QUEUE_EXIT"]
    prior_states = base.read(prior)
    rows = []
    for route in DIRS:
        for method in METHODS:
            tag = f"{UNIT}-{route.replace('_', '-')}-{method.lower()}"
            receipt = helper.receipt(tag)
            scope = SHARED / route / method / "drive"
            result = scope / "RESULT.json"
            audit = scope / "CURVATURE_BANK_AUDIT.json"
            row = {"route": route, "method": method, "prior": prior_states[route][method], "new": states[route][method]}
            if receipt.is_file():
                evidence.append(receipt)
                row["release"] = base.read(receipt)["release"]
                if result.is_file():
                    checked(base, result, receipt)
                    evidence.append(result)
                    row.update(steps=base.read(result)["actual_native"], terminal_distance_m=base.read(result)["goal_distance_m"])
                if audit.is_file():
                    checked(base, audit, receipt)
                    evidence.append(audit)
                    witness = base.read(audit)
                    row.update(grid_queries=witness["grid_queries"], grid_admissions=witness["grid_admissions"])
            elif scope.exists():
                row["new"] = "technical_censor"
                row["readback_pending"] = True
            rows.append(row)
    return rows, evidence


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait()
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    helper = load("phase_v2401_helper", EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    transport = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transport.OUT, transport.HERE, transport.WAVE = OUT, HERE, WAVE
    transport.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    rows, evidence = static_rows(base, helper, transport)
    matched = ABLAB / "minus30/PAIR/drive/RESULT.json"
    match_receipt = helper.receipt("phase-v2399-fixed-duration-minus30-comparison")
    transport.bound_git(base, matched, match_receipt)
    comparison = base.read(matched)
    assert comparison["passed"]
    final = OUT / "drive/RESULT.json"
    record.save(final, record.transport.encoded({
        "static_candidates": rows, "dynamic_comparison": comparison, "new_formal_tasks": 0,
    }))
    report = ROOT / "docs/PHASE_STATIC_SUPERVISOR_AND_DYNAMIC_ABLATION_20261206.md"
    with report.open("x") as stream:
        print("# Shared static fallback and matched dynamic ablation\n", file=stream)
        print("## Vertical static development\n", file=stream)
        print("Both candidate sets use the same two physical reference anchors, original safety limits and nominal methods. The shared supervisor adds the fixed 45-command fallback only after the original proposals fail certification. [Original four-direction results](PHASE_FOUR_DIRECTION_STATIC_20261206.md)\n", file=stream)
        print("| Direction | Method | Original | Expanded fallback | Physical steps | Terminal distance (m) | Accepted fallback actions | Archive |", file=stream)
        print("| --- | --- | --- | --- | ---: | ---: | ---: | --- |", file=stream)
        for row in rows:
            link = f"[Read back]({row['release']})" if "release" in row else "—"
            distance = f"{row['terminal_distance_m']:.3f}" if "terminal_distance_m" in row else "—"
            print(f"| {row['route'].replace('_full_pose', '').replace('_', ' → ')} | {row['method']} | {row['prior'].replace('_', ' ')} | {row['new'].replace('_', ' ')} | {row.get('steps', '—')} | {distance} | {row.get('grid_admissions', '—')} | {link} |", file=stream)
        print("\n## Dynamic B crossing at −0.30 m\n", file=stream)
        print("| Policy | Physical steps | Terminal distance (m) | Arrival |", file=stream)
        print("| --- | ---: | ---: | --- |", file=stream)
        labels = {"broad_fixed": "Broad forecast, 2,100 steps",
                  "dense_fixed": "Denser past history, 2,100 steps",
                  "dense_goal_aware": "Denser past history, goal-aware 2,600 steps"}
        for name, label in labels.items():
            arm = comparison["arms"][name]
            print(f"| {label} | {arm['actual_native']:,} | {arm['goal_distance_m']:.3f} | {'Yes' if arm['development_pose_arrival'] else 'No'} |", file=stream)
        forecast = comparison["broad_fixed_pair"]["same_measured_prefix_native"]
        duration = comparison["duration_pair"]["same_measured_prefix_native"]
        print(f"\nThe forecast contrast shares {forecast:,} exact measured steps, and the duration contrast shares {duration:,}. Exact replay and independent audits include the complete stop and causal forecast coverage. At +0.30 m, the earlier goal-aware run already selected the original 2,100-step duration. The evidence supports the two mechanisms in these fixed conditions under the declared periodic actor class. Formal comparison counts and population-level performance remain open. [Matched ablation archive]({base.read(match_receipt)['release']})", file=stream)
    original = ROOT / "docs/PHASE_FOUR_DIRECTION_STATIC_20261206.md"
    helper.publish(base, "summary", OUT, [*evidence, matched, match_receipt, report, original, HERE / "report.py"])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
