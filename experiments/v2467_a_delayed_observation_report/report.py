"""Publish the matched-pose follow-up and narrow the A1 mechanism claim."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2467-a-delayed-observation-report"
PAPER = ROOT / "docs/PHASE_A_MATCHED_DECISION_POSE_20261206.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    source_run = RUNS / "v2466_a_delayed_observation_audit"
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(source_run)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Verified A1 early-versus-delayed observation at matched measured decision poses."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    receipt = helper.receipt("phase-v2466-a-delayed-observation-audit-readout")
    earlier = helper.receipt("phase-v2462-a-mechanism-claim-readout-readout")
    saved = source_run / "drive/RESULT.json"
    binder.bound_git(base, saved, receipt)
    data = base.read(saved)
    late, early = data["delayed_arm"], data["active_arm_terminal"]
    pose = data["actual_decision_pose_match"]
    assert data["passed"] and pose["matched"] and pose["native_tick"] == 4000
    assert late["recovered_physical_classification"] == "arrival" and early["development_pose_arrival"]
    early_bound = data["active_arm_decision"]["certificate"]["actor_m"]
    late_bound = late["decisions"][0]["certificate"]["actor_m"]
    with PAPER.open("x") as stream:
        print("# Early and delayed observation at matched A1 decision poses\n", file=stream)
        print("The A1 +1 s case used seed 10060106 and a common verified reset and first lidar packet. "
              "The archived early-observation arm used 250 early and 750 later forward-control steps. "
              "The follow-up arm held initially and used one predeclared 1,000-step forward control "
              "with a fixed small heading correction. The correction was selected using a saved-root "
              "prediction before the new physical trial. The follow-up reused the early arm as its "
              "comparator and did not repeat it.\n", file=stream)
        print("| Observation timing | Measured bounds at 40 s (m) | Physical steps | Complete stop steps | "
              "Terminal distance (m) | Minimum physical clearance (m) |",
              "| --- | ---: | ---: | ---: | ---: | ---: |", sep="\n", file=stream)
        print(f"| Early | {early_bound:.6f} | {early['actual_native']:,} | {early['stop_native']:,} | "
              f"{early['goal_distance_m']:.6f} | {early['minimum_actual_clearance_m']:.6f} |", file=stream)
        print(f"| Delayed | {late_bound:.6f} | {late['actual_native']:,} | {late['complete_stop_native']:,} | "
              f"{late['terminal_distance_m']:.6f} | {late['physical_clearance_m']:.6f} |", file=stream)
        print(f"\nTheir actual 40-second roots differ by {pose['distance_m']:.6f} m and "
              f"{pose['heading_rad']:.6f} rad, within the registered 0.04 m and 0.035 rad limits. "
              "Each independently admitted the same 3,400-step action at the unchanged 0.243534 m "
              "prediction threshold and achieved a strict arrival after complete braking. "
              "Physical replay is exact, bad contacts are zero, and the restored causal audit "
              "covers the whole delayed trajectory using its own observations. The original "
              "V2465 technical censor remains recorded.\n", file=stream)
        print("The observed advantage over the original stationary-observation arm is compatible with "
              "more than one observation timing once the vehicle reaches a suitable decision pose. "
              "This tested trajectory supports the roles of vehicle pose and causal forecasting. "
              "The different steering and measurement histories constrain causal attribution to the "
              "two executed policies on this one condition. The earlier factorial readout remains "
              "unchanged and supplies the complementary offline comparison. Formal assignment "
              "counts are unchanged.\n", file=stream)
        print(f"[Earlier factorial comparison]({base.read(earlier)['release']}) · "
              f"[Audited physical follow-up]({base.read(receipt)['release']})", file=stream)
    (OUT / "drive").mkdir()
    record.save(OUT / "drive/RESULT.json", record.transport.encoded({
        "passed": True, "new_formal_tasks": 0, "new_physical_steps": 0, "actual_pose_match": pose,
        "measured_actor_bounds_m": {"early": early_bound, "delayed": late_bound},
        "terminal_distances_m": {"early": early["goal_distance_m"], "delayed": late["terminal_distance_m"]},
    }))
    helper.publish(base, "readout", OUT, [HERE / "report.py", once, PAPER, saved, receipt, earlier])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
