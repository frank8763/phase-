"""Publish the B opposite-perturbation comparison from verified physical records."""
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
WAVE = "phase-v2486-b-opposite-native-report"
PHYSICAL = RUNS / "v2485_b_opposite_native_feedback"
PARENT_WAVE = "phase-v2485-b-opposite-native-feedback"
PAPER = ROOT / "docs/PHASE_B_OPPOSITE_NATIVE_FEEDBACK_20261206.md"
METHODS = ("rpp", "dwa", "mppi")
AUDITS = ("PAIR_ENTRY_AUDIT", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT", "REPLAY")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def await_physical():
    terminal = PHYSICAL / "QUEUE_EXIT"
    deadline = time.monotonic() + 3700
    while not terminal.is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT_WAVE]).returncode == 0
        time.sleep(8)
    assert terminal.read_text().strip() == "0"
    if (PHYSICAL / "OWNED_CHILD").is_file():
        verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
        verify_closed(PHYSICAL)


def metric(row, key):
    value = row.get(key)
    return "—" if value is None else f"{value:.6f}"


def publish_table(record, archived, rows, values, id_long, prefix, entry_release):
    with PAPER.open("x") as stream:
        print("# Matched dynamic feedback at the opposite B perturbation\n", file=stream)
        print("The registered B condition shifted the actor position by +0.30 m and its phase by −4 s, "
              "with noisy-lidar seed 10060104. The archived dense causal controller and live RPP, "
              "DWA and MPPI arms used the same measured prefix and causal trigger. The live arms "
              "issued native commands every five steps and could refresh their causal forecast once, "
              "at the first refusal by the common safety gate. The dense comparator committed to "
              "2,100 forward steps and retained the same complete 2,200-step brake.\n", file=stream)
        print("| Arm | Whole outcome | Measured common prefix | Normal steps after prefix | "
              "Total vehicle steps | Terminal distance (m) | Heading error (rad) | "
              "Minimum clearance (m) | Release ID |",
              "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |", sep="\n", file=stream)
        print(f"| Dense causal commitment | Arrival | {prefix:,} | "
              f"{archived['normal_native']-prefix:,} | {archived['actual_native']:,} | "
              f"{metric(archived, 'goal_distance_m')} | {metric(archived, 'heading_error_rad')} | "
              f"{metric(archived, 'minimum_actual_clearance_m')} | {id_long} |", file=stream)
        for method, row in rows.items():
            actual = values.get(method, {})
            normal = row.get("normal_native")
            steps = row.get("actual_native")
            print(f"| {method.upper()} | {row['classification'].replace('_', ' ').capitalize()} | "
                  f"{row.get('same_measured_prefix_native', '—')} | "
                  f"{'—' if normal is None else format(normal-prefix, ',')} | "
                  f"{'—' if steps is None else format(steps, ',')} | "
                  f"{metric(actual, 'goal_distance_m')} | {metric(actual, 'heading_error_rad')} | "
                  f"{metric(actual, 'minimum_actual_clearance_m')} | {row.get('release_id', '—')} |", file=stream)

        print("\n| Arm | First live refresh step | Actor bound before (m) | Actor bound after (m) | "
              "Refresh decision | Final termination |",
              "| --- | ---: | ---: | ---: | --- | --- |", sep="\n", file=stream)
        for method, row in rows.items():
            refresh, *_ = row.get("causal_updates") or [None]
            if refresh is None:
                print(f"| {method.upper()} | — | — | — | — | {row.get('end', '—')} |", file=stream)
                continue
            before, after = refresh["original"], refresh["refreshed"] or {}
            decision = "admitted" if refresh["admitted"] else "refused"
            print(f"| {method.upper()} | {refresh['native']:,} | {metric(before, 'actor_m')} | "
                  f"{metric(after, 'actor_m')} | {decision} | {row.get('end', '—')} |", file=stream)
        print(f"\nThe entry proof for the shared hold and each analytic first action is in Release "
              f"{entry_release}. Each classifiable physical outcome required the complete brake, "
              "zero bad contacts, numerical replay and independent physical, causal and prefix audits. "
              "Both the actor position and phase differ from the original B study, and the comparator "
              "uses a different commitment policy from the live native feedback arms. The results "
              "describe this single development condition and do not estimate a success rate over "
              "independent maps or attribute the difference to an individual algorithm component. "
              "No formal assignment was added.", file=stream)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    await_physical()
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Audited native-feedback comparison at the opposite registered B perturbation."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [HERE / "report.py", once]

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path)

    site = RUNS / "v2407_joint_crossing_pairs/plus30"
    long_tag = "phase-v2407-joint-crossing-pairs-plus30-dense"
    anchor = site / "visible_crossing_B/DENSE/drive"
    archived = bind(anchor / "RESULT.json", long_tag)
    assert archived["development_pose_arrival"] and archived["full_stop_complete"]
    assert archived["stop_native"] == 2200 and archived["bad_contacts"] == 0
    for name in ("REPLAY", "TRAJECTORY_AUDIT", "INDEPENDENT_AUDIT"):
        assert bind(anchor / f"{name}.json", long_tag)["passed"]
    pair = bind(site / "PAIR/drive/RESULT.json", "phase-v2407-joint-crossing-pairs-plus30-pair")
    prefix = pair["shared_prefix"]["same_measured_prefix_native"]
    assert pair["passed"] and prefix == 3875
    qualifier_tag = "phase-v2484-b-opposite-native-entry-readout"
    qualification = bind(RUNS / "v2484_b_opposite_native_entry/drive/RESULT.json", qualifier_tag)
    assert qualification["passed"] and qualification["causal_root_native"] == prefix
    live = bind(PHYSICAL / "SUMMARY/drive/RESULT.json", PARENT_WAVE + "-summary")
    assert live["archived_long_comparator"] == archived
    rows = {method: dict(live["native_arms"][method]) for method in METHODS}
    values = {}
    for method, row in rows.items():
        if row["classification"] in ("technical_censor", "unexecuted"):
            continue
        drive = PHYSICAL / "plus30/visible_crossing_B" / method / "drive"
        tag = f"{PARENT_WAVE}-{method}-physical"
        terminal = bind(drive / "RESULT.json", tag)
        assert terminal["actual_native"] == row["actual_native"]
        assert terminal["full_stop_complete"] and terminal["stop_native"] == 2200
        assert terminal["bad_contacts"] == 0 and terminal["minimum_actual_clearance_m"] >= .15-1e-8
        assert prefix <= terminal["normal_native"] <= prefix + 2100
        assert all(bind(drive / f"{name}.json", tag)["passed"] for name in AUDITS)
        assert base.read(drive / "PAIR_ENTRY_AUDIT.json")["same_measured_prefix_native"] == prefix
        assert len(row["causal_updates"]) <= 1
        if not terminal["development_pose_arrival"] and terminal["termination"] == "B_NATIVE_POSE_STOP":
            row["classification"] = "safe_nonarrival_after_pose_stop"
        values[method] = terminal

    long_id = base.read(helper.receipt(long_tag))["release_id"]
    qualification_id = base.read(helper.receipt(qualifier_tag))["release_id"]
    publish_table(record, archived, rows, values, long_id, prefix, qualification_id)
    (OUT / "drive").mkdir()
    record.save(OUT / "drive/RESULT.json", record.transport.encoded({
        "passed": True, "shared_prefix_native": prefix, "anchor": archived,
        "anchor_release_id": long_id, "native_arms": rows,
        "entry_release_id": qualification_id, "new_formal_tasks": 0,
        "new_physical_steps_from_report": 0,
    }))
    receipt = helper.publish(base, "readout", OUT, [*source, PAPER])
    binder.bound_git(base, PAPER, receipt)
    binder.bound_git(base, OUT / "drive/RESULT.json", receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
