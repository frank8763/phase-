"""Verify and format the A1 native feedback developmental comparison."""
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
WAVE = "phase-v2473-a-native-feedback-paper-table"
PARENT = RUNS / "v2472_a_dwa_mppi_common_dynamic"
CASE = "visible_crossing_A"
PAPER = ROOT / "docs/PHASE_A_DYNAMIC_NATIVE_FEEDBACK_20261206.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def wait_for_complete():
    terminal = PARENT / "QUEUE_EXIT"
    until = time.monotonic() + 2100
    while not terminal.is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2472-a-dwa-mppi-common-dynamic"]).returncode == 0
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)


def summarize(base, binder, helper, source):
    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend([path, receipt])
        return base.read(path)

    rpp_scope = RUNS / "v2470_a_rpp_common_dynamic_controller"
    rpp = bind(rpp_scope / "SUMMARY/drive/RESULT.json", "phase-v2470-a-rpp-common-dynamic-controller-summary")["rpp"]
    remaining = bind(PARENT / "SUMMARY/drive/RESULT.json",
                     "phase-v2472-a-dwa-mppi-common-dynamic-summary")["native_arms"]
    macro = bind(RUNS / "v2466_a_delayed_observation_audit/drive/RESULT.json",
                 "phase-v2466-a-delayed-observation-audit-readout")["delayed_arm"]
    attribution = bind(RUNS / "v2471_a_rpp_refusal_attribution/drive/RESULT.json",
                       "phase-v2471-a-rpp-refusal-attribution-readout")
    native = {}
    for arm, original, status, tag in (
        ("RPP", rpp_scope, rpp, "phase-v2470-a-rpp-common-dynamic-controller-rpp-physical"),
        ("DWA", PARENT / "dwa", remaining["dwa"], "phase-v2472-a-dwa-mppi-common-dynamic-dwa-physical"),
        ("MPPI", PARENT / "mppi", remaining["mppi"], "phase-v2472-a-dwa-mppi-common-dynamic-mppi-physical"),
    ):
        row = dict(status)
        if row["classification"] not in ("technical_censor", "unexecuted"):
            drive = original / CASE / "NAVIGATE/drive"
            terminal = bind(drive / "RESULT.json", tag)
            assert terminal["stop_native"] == 2200 and terminal["full_stop_complete"]
            for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT", "PAIR_ENTRY_AUDIT"):
                check = bind(drive / f"{name}.json", tag)
                assert check["passed"]
                if name == "PAIR_ENTRY_AUDIT":
                    assert check["same_measured_prefix_native"] == 4000
            row["physical_control_steps_after_shared_prefix"] = terminal["normal_native"] - 4000
            row["bad_contacts"] = terminal["bad_contacts"]
            row["stop_steps"] = terminal["stop_native"]
        native[arm] = row
    return macro, native, attribution


def describe_report(macro, native, attribution):
    rows = {**native, "Full-stop-aware long commitment": {
        "classification": macro["recovered_physical_classification"], "physical_native": macro["actual_native"],
        "bad_contacts": macro["bad_contacts"], "terminal_distance_m": macro["terminal_distance_m"],
        "clearance_m": macro["physical_clearance_m"], "stop_steps": macro["complete_stop_native"],
        "physical_control_steps_after_shared_prefix": macro["actual_native"] - macro["complete_stop_native"] - 4000,
    }}
    with PAPER.open("x") as stream:
        print("# Native dynamic feedback and long commitment on one A1 crossing\n", file=stream)
        print("The +1 s A1 condition used sensing seed 10060106. Each observed comparison shares "
              "the complete first 4,000 measured native steps, including state, controls, contacts and noisy "
              "measurements. The methods use the same 40-second decision root, public route, causal actor "
              "forecast and physical/predictive safety margins. Native feedback uses the original controller "
              "and five-step cadence. The shared gate requires a complete 2,200-step stop after each candidate. "
              "The development long-commitment arm certifies a 3,400-step action with the same complete stop.\n", file=stream)
        print("| Policy | Physical classification | Actual steps | Normal feedback or commitment steps after root | "
              "Full stop steps | Terminal distance (m) | Minimum physical clearance (m) | Bad contacts |",
              "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |", sep="\n", file=stream)
        for name, row in rows.items():
            number = lambda key: "—" if row.get(key) is None else f"{row[key]:,}"
            metres = lambda key: "—" if row.get(key) is None else f"{row[key]:.6f}"
            print(f"| {name} | {row['classification'].replace('_',' ')} | {number('physical_native')} | "
                  f"{number('physical_control_steps_after_shared_prefix')} | {number('stop_steps')} | "
                  f"{metres('terminal_distance_m')} | {metres('clearance_m')} | {number('bad_contacts')} |", file=stream)
        print("\nThe long-commitment endpoint comes from the fully verified supplement on the original "
              "recorded trial. Its original audit-entry technical censor remains recorded. Each complete "
              "native-feedback row has an independent physical and causal audit and exact full-state replay.\n", file=stream)
        grid = attribution["forecast_grid"]
        first = attribution["original"]
        original = first["certificate"]["actor_m"]
        updated, = [row for row in grid if row["envelope"] == "fresh" and row["speed"] == "native"
                    and row["curvature"] == "native" and row["action_native"] == 5]
        best_short = max(row["actor_m"] for row in grid if row["action_native"] == 5)
        long_pass = sum(row["common_safety_prediction_pass"] and row["terminal_pose_prediction_pass"]
                        for row in grid if row["action_native"] != 5)
        assert not attribution["measured_stop_root_eligible"]
        print(f"RPP first refused at native step {attribution['first_refusal_native']:,}. The shared actor "
              f"margin was {original:.6f} m, and a fresh estimate from the same measured history gave "
              f"{updated['actor_m']:.6f} m. The best five-step check in the fixed factorial grid reached "
              f"{best_short:.6f} m versus the original 0.243534 m floor. {long_pass} long numerical "
              "predictions met clearance and terminal pose, with a moving source state that failed the "
              "registered stationary-root condition for a long command. All substituted forecasts were "
              "offline, and measured actor coverage was checked across every evaluated horizon.\n", file=stream)
        print("The paired development result tests native short feedback against a shared, verified long "
              "commitment on this particular crossing. Earlier certification of a full commitment can "
              "preserve transit opportunities before a short command and its immediate stop become "
              "infeasible. A formal ranking across routes, actor realizations and sensing seeds requires "
              "additional paired measurements. Formal assignment counts are unchanged.", file=stream)
    return rows


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_for_complete()
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Audited A1 native dynamic feedback and long-commitment paper comparison."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, HERE / "report.py"]
    macro, native, attribution = summarize(base, binder, helper, source)
    rows = describe_report(macro, native, attribution)
    (OUT / "drive").mkdir()
    record.save(OUT / "drive/RESULT.json", record.transport.encoded({
        "passed": True, "physical_rows": rows, "new_physical_steps": 0, "new_formal_tasks": 0,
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
