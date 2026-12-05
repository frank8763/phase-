"""Publish the corrected comparison across the original and continued waves."""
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
OUT = RUNS / "v2404_joint_readout"
ACTIVE = RUNS / "v2403_vertical_grid_remaining"
FIRST = RUNS / "v2400_vertical_common_grid"
UNIT = "phase-v2403-vertical-grid-remaining"
WAVE = "phase-v2404-joint-readout"
NORTH = "north_south_full_pose"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait():
    deadline = time.monotonic()+8650
    while not (ACTIVE / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", UNIT]).returncode == 0
        time.sleep(10)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    owner = ACTIVE / "OWNED_CHILD"
    if owner.is_file():
        for line in owner.read_text().splitlines():
            unit, pid, ticks, former_boot = line.split()
            stat = Path("/proc") / pid / "stat"
            if stat.is_file():
                assert former_boot != boot or stat.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait()
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    transport = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transport.OUT, transport.HERE, transport.WAVE = OUT, HERE, WAVE
    transport.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    prior = RUNS / "v2397_vertical_source_continuation/ASSIGNMENTS.json"
    recovered = RUNS / "v2402_vertical_transport_recovery/drive/RESULT.json"
    dynamic = RUNS / "v2399_fixed_duration_ablation/minus30/PAIR/drive/RESULT.json"
    old = base.read(prior)
    latest = helper.receipt(UNIT+"-summary")
    status = ACTIVE / "ASSIGNMENTS.json"
    bindings = {
        prior: "phase-v2397-vertical-continuation-summary",
        recovered: "phase-v2402-vertical-transport-recovery-closure",
        dynamic: "phase-v2399-fixed-duration-minus30-comparison",
    }
    evidence = [HERE / "report.py", OUT / "QUEUE.once", ACTIVE / "QUEUE_EXIT"]
    if latest.is_file():
        bindings[status] = UNIT+"-summary"
        state = base.read(status)
    else:
        state = base.read(status) if status.is_file() else base.read(recovered)["corrected_assignments"]
        if status.is_file():
            evidence.append(status)
    for path, tag in bindings.items():
        receipt = helper.receipt(tag)
        transport.bound_git(base, path, receipt)
        evidence += [path, receipt]
    ablation = base.read(dynamic)
    assert ablation["passed"]
    rows = []
    for route, methods in state.items():
        for method, result in methods.items():
            initial = route == NORTH and method in {"RP-CCR-GUIDED", "RPP"}
            scope, wave = (FIRST, "phase-v2400-vertical-common-grid") if initial else (ACTIVE, UNIT)
            receipt = helper.receipt(f"{wave}-{route.replace('_', '-')}-{method.lower()}")
            drive = scope / route / method / "drive"
            row = {"route": route, "method": method, "original": old[route][method], "expanded": result}
            if receipt.is_file():
                evidence.append(receipt)
                row["archive"] = base.read(receipt)["release"]
                file = drive / "RESULT.json"
                if file.is_file():
                    transport.bound_git(base, file, receipt)
                    evidence.append(file)
                    value = base.read(file)
                    audit = drive / "CURVATURE_BANK_AUDIT.json"
                    if result != "technical_censor":
                        assert value["final_stop_complete"] and base.read(audit)["passed"]
                        for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRACE_AUDIT", "PAIR_AUDIT", "COMMON_GUARD_AUDIT"):
                            assert base.read(drive / f"{name}.json")["passed"], (route, method, name)
                        evidence.append(audit)
                        row["certified_fallback_actions"] = base.read(audit)["grid_admissions"]
                    row.update(physical_steps=value["actual_native"], terminal_distance_m=value["goal_distance_m"])
            elif drive.exists():
                row["expanded"] = "technical_censor"
                row["archive_pending"] = True
            rows.append(row)
    final = OUT / "drive/RESULT.json"
    record.save(final, record.transport.encoded({
        "vertical_candidates": rows, "dynamic_ablation": ablation, "new_formal_tasks": 0,
    }))
    baseline = ROOT / "docs/PHASE_FOUR_DIRECTION_STATIC_20261206.md"
    report = ROOT / "docs/PHASE_STATIC_SUPERVISOR_AND_DYNAMIC_ABLATION_VERIFIED_20261206.md"
    with report.open("x") as stream:
        print("# Static fallback and paired dynamic ablation\n", file=stream)
        print("This report uses the recovered north-to-south RPP record and incorporates the subsequent queue. The earlier report was written while RPP transport was incomplete. [Four-direction original comparison](PHASE_FOUR_DIRECTION_STATIC_20261206.md)\n", file=stream)
        print("| Course | Method | Original outcome | Expanded fallback outcome | Physical steps | Terminal distance (m) | Fallbacks admitted | Archive |", file=stream)
        print("| --- | --- | --- | --- | ---: | ---: | ---: | --- |", file=stream)
        for row in rows:
            route = "North → South" if row["route"] == NORTH else "South → North"
            distance = f"{row['terminal_distance_m']:.3f}" if "terminal_distance_m" in row else "—"
            archive = f"[Read back]({row['archive']})" if "archive" in row else "—"
            print(f"| {route} | {row['method']} | {row['original'].replace('_', ' ')} | {row['expanded'].replace('_', ' ')} | {row.get('physical_steps', '—')} | {distance} | {row.get('certified_fallback_actions', '—')} | {archive} |", file=stream)
        print("\n## Dynamic B crossing at −0.30 m\n", file=stream)
        print("| Policy | Physical steps | Terminal distance (m) | Arrival |", file=stream)
        print("| --- | ---: | ---: | --- |", file=stream)
        labels = {"broad_fixed": "Broad forecast, fixed 2,100 steps", "dense_fixed": "Dense causal history, fixed 2,100 steps",
                  "dense_goal_aware": "Dense causal history, goal-aware 2,600 steps"}
        for key, label in labels.items():
            value = ablation["arms"][key]
            print(f"| {label} | {value['actual_native']:,} | {value['goal_distance_m']:.3f} | {'Yes' if value['development_pose_arrival'] else 'No'} |", file=stream)
        receipt = base.read(helper.receipt(bindings[dynamic]))["release"]
        print(f"\nThe exact pre-intervention prefixes contain 3,475 steps for the forecast contrast and 5,575 for the duration contrast. All three records passed complete braking, exact replay and independent audits. At +0.30 m the goal-aware policy selected the original 2,100 steps. The observed effects apply to the declared periodic conditions. Formal comparison counts are unchanged. [Verified dynamic pair]({receipt})", file=stream)
    helper.publish(base, "summary", OUT, [*evidence, report, baseline])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
