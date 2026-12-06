"""Report registered denominators and audited pairwise results for the new static maps."""
from collections import Counter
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
WAVE = "phase-v2516-heldout-static-readout"
PARENT = RUNS / "v2514_heldout_static_four_methods"
UNIT = "phase-v2514-heldout-static-four-methods"
PAPER = ROOT / "docs/PHASE_HELDOUT_STATIC_CONFIRMATION_20261206.md"
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")
STATUSES = ("strict_arrival","safety_refusal","timeout_or_other_nonarrival","technical_censor","unexecuted")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    until = time.monotonic()+6100
    marker = PARENT / "QUEUE_EXIT"
    while not marker.is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", UNIT]).returncode == 0
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    helper.WAVE, helper.OUT, helper.HERE = WAVE, OUT, HERE
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, HERE / "report.py"]

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path)

    summary = bind(PARENT / "SUMMARY/drive/RESULT.json", UNIT + "-summary")
    assert summary["registered_static_assignments"] == 8
    registration = bind(EXP / "v2512_heldout_map_registration/REGISTRATION.json",
                        "phase-v2512-heldout-map-registration-readout")
    assert tuple(registration["candidate_methods"]) == METHODS
    counts = {method: Counter() for method in METHODS}
    paired = {method: {"matched_maps": 0, "rp_ccr_minus_baseline_arrivals": 0} for method in METHODS[1:]}
    detailed = {}
    for key, row in summary["layouts"].items():
        candidates = row["candidates"]
        assert set(candidates) == set(METHODS)
        detailed[key] = {}
        for method in METHODS:
            outcome = dict(candidates[method])
            label = outcome["classification"]
            assert label in STATUSES
            counts[method][label] += 1
            if label not in ("unexecuted", "technical_censor"):
                tag = f"{UNIT}-{key.replace('_','-')}-{method.lower()}"
                drive = PARENT / key / method / "drive"
                actual = bind(drive / "RESULT.json", tag)
                assert actual["actual_native"] == outcome["actual_native"]
                assert actual["goal_distance_m"] == outcome["terminal_distance_m"]
                assert actual["final_stop_complete"] and actual["stop_native"] == 2200 and actual["bad_contacts"] == 0
                for name in ("REPLAY","INDEPENDENT_AUDIT","TRACE_AUDIT","PAIR_AUDIT",
                             "COMMON_GUARD_AUDIT","CURVATURE_BANK_AUDIT"):
                    assert bind(drive / (name+".json"), tag)["passed"]
                outcome["goal_yaw_error_rad"] = actual["heading_error_rad"]
                outcome["final_speed_m_s"] = actual["final_translation_speed_m_s"]
            detailed[key][method] = outcome
        rp = detailed[key]["RP-CCR"]["classification"]
        for method in METHODS[1:]:
            comparator = detailed[key][method]["classification"]
            if {rp, comparator} & {"technical_censor", "unexecuted"}:
                continue
            paired[method]["matched_maps"] += 1
            paired[method]["rp_ccr_minus_baseline_arrivals"] += int(rp=="strict_arrival")-int(comparator=="strict_arrival")

    with PAPER.open("x") as stream:
        print("# Phase static confirmation on two registered layouts\n", file=stream)
        print("The registry covers two changed layouts and four methods. The north opening produced no qualified "
              "route in the frozen work bound. The south layout had a geometry-qualified route and a separately "
              "audited physical reference. The eight assignments stay in the ledger.\n", file=stream)
        print("| Method | Strict arrival | Safety refusal | Other nonarrival | Technical censor | Unexecuted |",
              "| --- | ---: | ---: | ---: | ---: | ---: |",sep="\n",file=stream)
        for method in METHODS:
            print("| " + method + " | " + " | ".join(str(counts[method][key]) for key in STATUSES) + " |",file=stream)
        print("\n| Layout | Method | Outcome | Native steps | Final range (m) | Minimum clearance (m) | Release |",
              "| --- | --- | --- | ---: | ---: | ---: | ---: |",sep="\n",file=stream)
        for key, entries in detailed.items():
            for method, outcome in entries.items():
                d,c=outcome.get("terminal_distance_m"),outcome.get("minimum_clearance_m")
                print(f"| {key} | {method} | {outcome['classification'].replace('_',' ')} | "
                      f"{outcome.get('actual_native','—')} | {'—' if d is None else format(d,'.6f')} | "
                      f"{'—' if c is None else format(c,'.6f')} | {outcome.get('release_id','—')} |", file=stream)
        print("\nEach valid method result uses the same public layout, paired initial model and state, "
              "first noisy lidar packet, command domain, physical horizon, full brake and independent audits. "
              "Controller-specific solver work remains visible in the native traces. The independent paired "
              "sample count is given by the genuinely completed maps. The available map count supports "
              "descriptive comparisons; cross-layout uncertainty remains open.",file=stream)

    (OUT/"drive").mkdir()
    result = OUT / "drive/RESULT.json"
    record.save(result,record.transport.encoded({
        "passed": True,"registered_static_assignments":8,"counts":counts,"paired_vs_rp_ccr":paired,
        "details":detailed,"new_physical_steps_from_readout":0,
    }))
    receipt = helper.publish(base,"readout",OUT,[*source,PAPER])
    binder.bound_git(base,result,receipt)
    binder.bound_git(base,PAPER,receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
