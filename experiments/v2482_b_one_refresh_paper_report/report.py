"""Bind the live B refresh outcomes and the offline replacement evidence."""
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
WAVE = "phase-v2482-b-one-refresh-paper-report"
PHYSICAL = RUNS / "v2481_b_one_refresh_feedback"
PARENT_WAVE = "phase-v2481-b-one-refresh-feedback"
PAPER = ROOT / "docs/PHASE_B_NATIVE_FORECAST_REFRESH_20261206.md"
METHODS = ("dwa", "mppi")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def await_physical():
    marker = PHYSICAL / "QUEUE_EXIT"
    until = time.monotonic() + 2700
    while not marker.is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT_WAVE]).returncode == 0
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PHYSICAL)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    await_physical()
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "B controlled forecast replacement and one live refresh, with original physical records preserved."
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

    original = bind(RUNS / "v2478_b_native_feedback_audit_closure/drive/RESULT.json",
                    "phase-v2478-b-native-feedback-audit-closure-readout")["arms"]
    offline = bind(RUNS / "v2480_b_native_forecast_refresh/drive/RESULT.json",
                   "phase-v2480-b-native-forecast-refresh-readout")
    live = bind(PHYSICAL / "SUMMARY/drive/RESULT.json", PARENT_WAVE + "-summary")["native_arms"]
    for method in METHODS:
        row = live[method]
        if row["classification"] in ("technical_censor", "unexecuted"):
            continue
        drive = PHYSICAL / "minus30/visible_crossing_B" / method / "drive"
        tag = f"{PARENT_WAVE}-{method}-physical"
        terminal = bind(drive / "RESULT.json", tag)
        for name in ("PAIR_ENTRY_AUDIT", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT", "REPLAY"):
            assert bind(drive / f"{name}.json", tag)["passed"]
        assert terminal["stop_native"] == 2200 and terminal["full_stop_complete"]
        assert len(row["causal_updates"]) <= 1

    with PAPER.open("x") as stream:
        print("# Forecast freshness at the B native-feedback refusal\n", file=stream)
        print("The first B native-feedback study used a fixed causal envelope from the measured 3,045-step root. "
              "A controlled saved-input diagnostic holds each refused command and its 2,200-step brake fixed, "
              "and updates only the actor envelope using additional noisy lidar available at that exact "
              "physical refusal. Forecast coverage is checked against the retained actor witness.\n", file=stream)
        print("| Method | Added actual packets | Retained actor bound (m) | Updated actor bound (m) | "
              "Updated full-stop gate |", "| --- | ---: | ---: | ---: | --- |", sep="\n", file=stream)
        for method, row in offline["arms"].items():
            prior, fresh = (row["analytic_comparison"][name] for name in ("retained","fresh"))
            verdict = "admitted" if fresh["common_safety_prediction_pass"] else "refused"
            print(f"| {method.upper()} | {row['additional_measured_packets']} | {prior['actor_m']:.6f} | "
                  f"{fresh['actor_m']:.6f} | {verdict} |", file=stream)
        print("\nThe live follow-up ran DWA and MPPI prospectively and allowed exactly one forecast refresh, "
              "at the first live common-gate refusal. The sensing timing, controllers, original time budget, "
              "state domain, command domain and full stopping requirements were preserved.\n", file=stream)
        print("| Method | Original audited physical result | Refreshed physical result | Actual steps after "
              "the shared prefix | Terminal distance (m) | Live refresh |",
              "| --- | --- | --- | ---: | ---: | --- |", sep="\n", file=stream)
        for method in METHODS:
            row = live[method]
            classification = row["classification"].replace("_", " ")
            before = original[method]["recovered_physical_classification"].replace("_", " ")
            normal = row.get("normal_native")
            distance = row.get("terminal_distance_m")
            update, *_ = row.get("causal_updates") or [None]
            if update is None:
                text = "—"
            else:
                text = ("admitted" if update["admitted"] else "refused") + f" at {update['native']:,}"
            print(f"| {method.upper()} | {before} | {classification} | "
                  f"{'—' if normal is None else normal-3045} | "
                  f"{'—' if distance is None else format(distance, '.6f')} | {text} |", file=stream)
        print("\nThe original fixed-envelope B feedback assignments retain their recorder-clock technical "
              "censors alongside the independently recovered physical classifications. A refresh decision "
              "alone establishes local admissibility. The audited terminal rows specify the realized "
              "whole-run outcomes. The B setting and these follow-ups are development evidence. Formal "
              "assignment counts are unchanged.", file=stream)
    (OUT / "drive").mkdir()
    record.save(OUT / "drive/RESULT.json", record.transport.encoded({
        "passed": True, "original": original, "offline": offline["arms"], "live_refresh": live,
        "new_physical_steps": 0, "new_formal_tasks": 0,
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
