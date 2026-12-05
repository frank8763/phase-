"""Report the static route change and preserve comparability of the candidates."""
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
OUT = RUNS / "v2413_static_reserve_readout"
TRIAL = RUNS / "v2411_static_tracking_reserve_trial"
FIGURE = RUNS / "v2412_matched_dynamic_figure"
TAG = "phase-v2411-static-tracking-reserve"
WAVE = "phase-v2413-static-reserve-readout"
DIRECTIONS = ("north_south_full_pose", "south_north_full_pose")
METHODS = ("RP-CCR-GUIDED", "RPP", "DWA", "MPPI")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait():
    deadline = time.monotonic()+9500
    figure_unit = "phase-v2412-matched-dynamic-figure"
    while not (FIGURE / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", figure_unit]).returncode == 0
        time.sleep(10)
    assert (TRIAL / "QUEUE_EXIT").is_file()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    children = TRIAL / "OWNED_CHILD"
    if children.exists():
        for line in children.read_text().splitlines():
            unit, pid, ticks, previous = line.split()
            path = Path("/proc") / pid / "stat"
            if path.is_file():
                assert previous != boot or path.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit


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
    sources = {HERE / "report.py", OUT / "QUEUE.once"}
    receipts = {}

    def readback(path, tag):
        receipt = helper.receipt(tag)
        entry = transport.bound_git(base, path, receipt)
        sources.update((path, receipt))
        receipts[tag] = entry["release"]
        return base.read(path)

    states = TRIAL / "ASSIGNMENTS.json"
    if helper.receipt(TAG+"-summary").is_file():
        outcomes = readback(states, TAG+"-summary")
    else:
        outcomes = base.read(states) if states.is_file() else {}
        if states.is_file():
            sources.add(states)
    org = RUNS / "v2397_vertical_source_continuation/ASSIGNMENTS.json"
    original = readback(org, "phase-v2397-vertical-continuation-summary")
    geom = RUNS / "v2410_static_tracking_reserve/drive/RESULT.json"
    geometry = readback(geom, TAG+"-geometry")["cases"]
    result = {}
    for direction, route in zip(DIRECTIONS, geometry, strict=True):
        state = outcomes.get(direction, {})
        key = direction.replace("_", "-")
        candidate = state.get("candidates", {})
        row = {"route": direction, "planning_lower_bound_m": route.get("continuous_clearance_m"),
               "reference_status": state.get("reference", "unexecuted"),
               "reference_certificate_status": state.get("reference_certificate", "unexecuted"), "methods": {}}
        ref = TRIAL / direction / "REFERENCE/drive/RESULT.json"
        reference_tag = f"{TAG}-{key}-reference"
        if ref.is_file() and helper.receipt(reference_tag).is_file():
            arrived = readback(ref, reference_tag)
            row["reference_steps"] = arrived["actual_native"]
            row["reference_goal_distance_m"] = arrived["goal_distance_m"]
        cert = TRIAL / direction / "CERTIFICATE/drive/RESULT.json"
        certificate_tag = f"{TAG}-{key}-certificate"
        if cert.is_file() and helper.receipt(certificate_tag).is_file():
            verified = readback(cert, certificate_tag)
            row["reference_nominal_requests_rejected"] = verified["nominal_refusal_count"]
        for method in METHODS:
            lane = TRIAL / direction / method / "drive"
            tag = f"{TAG}-{key}-{method.lower()}"
            source_file = lane / "RESULT.json"
            entry = {"original": original[direction][method], "route_reserve": candidate.get(method, "unexecuted")}
            if source_file.is_file() and helper.receipt(tag).is_file():
                data = readback(source_file, tag)
                for audit in ("REPLAY", "INDEPENDENT_AUDIT", "TRACE_AUDIT", "COMMON_GUARD_AUDIT", "CURVATURE_BANK_AUDIT", "PAIR_AUDIT"):
                    assert readback(lane / f"{audit}.json", tag)["passed"]
                assert data["stop_native"] == 2200 and data["final_stop_complete"]
                entry.update(steps=data["actual_native"], terminal_distance_m=data["goal_distance_m"], archive=receipts[tag])
            elif lane.exists():
                entry["route_reserve"] = "technical_censor"
            row["methods"][method] = entry
        result[direction] = row

    result_path = OUT / "drive/RESULT.json"
    record.save(result_path, record.transport.encoded({"directions": result, "new_formal_tasks": 0}))
    report = ROOT / "docs/PHASE_VERTICAL_TRACKING_RESERVE_20261206.md"
    with report.open("x") as out:
        print("# Static vertical routes with tracking reserve\n", file=out)
        print("The new course design used a fixed 0.30 m continuous nominal floor. Both directions retain the original endpoints and vehicle thresholds. Each candidate uses the original small fallback and common supervisor. The new route is the trial intervention.\n", file=out)
        print("| Direction | Continuous route clearance (m) | Reference outcome | Reference nominal requests rejected |", file=out)
        print("| --- | ---: | --- | ---: |", file=out)
        for key, row in result.items():
            name = key.replace("_full_pose", "").replace("_", " → ")
            print(f'| {name} | {row["planning_lower_bound_m"]:.3f} | {row["reference_status"]} | {row.get("reference_nominal_requests_rejected", "—")} |', file=out)
        print("\n| Direction | Candidate | Original | New route | Physical steps | Terminal range (m) | Archive |", file=out)
        print("| --- | --- | --- | --- | ---: | ---: | --- |", file=out)
        for key, row in result.items():
            name = key.replace("_full_pose", "").replace("_", " → ")
            for method, entry in row["methods"].items():
                range_m = f'{entry["terminal_distance_m"]:.3f}' if "terminal_distance_m" in entry else "—"
                archive = f'[Read back]({entry["archive"]})' if "archive" in entry else "—"
                print(f'| {name} | {method} | {entry["original"].replace("_", " ")} | {entry["route_reserve"].replace("_", " ")} | {entry.get("steps", "—")} | {range_m} | {archive} |', file=out)
        print("\nThe outcomes are paired developments on one map. The two directions and the revised route do not establish population-level superiority. The scope retains the old DWA technical censor and adds no formal trials. [Reference certificate diagnosis](PHASE_JOINT_CROSSING_AND_REFERENCE_DIAGNOSIS_20261206.md)", file=out)
    helper.publish(base, "summary", OUT, [report, *sorted(sources)])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
