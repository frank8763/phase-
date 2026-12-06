"""Collect the two formal static registries and retain every registered method slot."""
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
WAVE = "phase-v2521-combined-heldout-static-readout"
PAPER = ROOT / "docs/PHASE_COMBINED_HELDOUT_STATIC_20261206.md"
PREVIOUS = RUNS / "v2520_heldout_delayed_visibility"
PREVIOUS_WAVE = "phase-v2520-heldout-delayed-visibility"
WAVES = (
    ("v2514_heldout_static_four_methods", "phase-v2514-heldout-static-four-methods",
     "v2512_heldout_map_registration", "phase-v2512-heldout-map-registration-readout"),
    ("v2519_heldout_layout_extension_four_methods", "phase-v2519-heldout-layout-extension-four-methods",
     "v2517_heldout_layout_extension", "phase-v2517-heldout-layout-extension-readout"),
)
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")
STATUSES = ("strict_arrival", "safety_refusal", "timeout_or_other_nonarrival", "technical_censor", "unexecuted")
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "TRACE_AUDIT", "PAIR_AUDIT", "COMMON_GUARD_AUDIT",
          "CURVATURE_BANK_AUDIT")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    until = time.monotonic()+18700
    marker = PREVIOUS / "QUEUE_EXIT"
    while not marker.is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", PREVIOUS_WAVE]).returncode == 0
        time.sleep(8)
    verify = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    helper.WAVE, helper.OUT, helper.HERE = WAVE, OUT, HERE
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    source = [once, HERE / "report.py"]

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path)

    totals = {method: Counter() for method in METHODS}
    outcomes = {}
    matched = {method: [] for method in METHODS[1:]}
    for name, wave, scenario, registration_tag in WAVES:
        root = RUNS / name
        verify(root)
        summary = bind(root / "SUMMARY/drive/RESULT.json", wave + "-summary")
        assert summary["registered_static_assignments"] == 8
        registered = bind(EXP / scenario / "REGISTRATION.json", registration_tag)
        assert tuple(registered["candidate_methods"]) == METHODS
        by_layout = {item["id"]: item for item in registered["cases"]}
        assert set(by_layout) == set(summary["layouts"])
        for key, row in summary["layouts"].items():
            assert key not in outcomes and set(row["candidates"]) == set(METHODS)
            entries = outcomes[key] = {"reference": row["reference"], "geometry": row["geometry"], "candidates": {}}
            for method, result in row["candidates"].items():
                state = result["classification"]
                assert state in STATUSES
                totals[method][state] += 1
                if state in ("technical_censor", "unexecuted"):
                    entries["candidates"][method] = result
                    continue
                tail = root / key / method / "drive"
                tag = wave+"-"+key.replace("_","-")+"-"+method.lower()
                actual = bind(tail / "RESULT.json", tag)
                assert all(bind(tail / (a+".json"), tag)["passed"] for a in AUDITS)
                assert actual["final_stop_complete"]
                assert actual["stop_native"] == 2200 and actual["bad_contacts"] == 0
                assert actual["development_pose_arrival"] == (state == "strict_arrival")
                entries["candidates"][method] = {
                    **result, "heading_error_rad": actual["heading_error_rad"],
                    "final_translation_speed_m_s": actual["final_translation_speed_m_s"],
                }
            left = entries["candidates"]["RP-CCR"]
            for method in METHODS[1:]:
                right = entries["candidates"][method]
                if {left["classification"],right["classification"]} & {"unexecuted","technical_censor"}:
                    continue
                matched[method].append({
                    "layout": key,
                    "arrival_difference": int(left["classification"]=="strict_arrival")-
                                          int(right["classification"]=="strict_arrival"),
                    "rp_ccr_minus_comparator_end_distance_m": left["terminal_distance_m"]-right["terminal_distance_m"],
                })

    with PAPER.open("x") as stream:
        print("# Formal static comparisons on the two held-out registries\n",file=stream)
        print("The two preregistered layout groups contain 16 assignments. Each actual method comparison "
              "pairs the compiled map, native-zero state, initial noisy lidar, control cadence, safety gate, "
              "normal execution cap and full braking tail. Separate reference navigation verifies "
              "physical route feasibility on admitted layouts.\n",file=stream)
        print("| Method | Arrival | Safety refusal | Other nonarrival | Technical censor | Unexecuted |",
              "| --- | ---: | ---: | ---: | ---: | ---: |",sep="\n",file=stream)
        for method in METHODS:
            print("| "+method+" | "+" | ".join(str(totals[method][k]) for k in STATUSES)+" |",file=stream)
        print("\n| Layout | Method | Outcome | Actual steps | End distance (m) | Measured clearance (m) |",
              "| --- | --- | --- | ---: | ---: | ---: |",sep="\n",file=stream)
        for key, row in outcomes.items():
            for method in METHODS:
                item=row["candidates"][method]
                distance=item.get("terminal_distance_m")
                clearance=item.get("minimum_clearance_m")
                print(f"| {key} | {method} | {item['classification'].replace('_',' ')} | "
                      f"{item.get('actual_native','—')} | {'—' if distance is None else format(distance,'.6f')} | "
                      f"{'—' if clearance is None else format(clearance,'.6f')} |",file=stream)
        print("\n| Comparator | Matched physical layouts | RP-CCR strict arrivals minus comparator |",
              "| --- | ---: | ---: |",sep="\n",file=stream)
        for method, cells in matched.items():
            print(f"| {method} | {len(cells)} | "
                  f"{sum(item['arrival_difference'] for item in cells) if cells else '—'} |",file=stream)
        print("\nPair counts use genuinely completed layouts and preserve the registered denominators. "
              "The maps share the original Phase arena and vehicle family. The evidence allows "
              "description of the observed contrasts and leaves broader cross-family uncertainty open.",file=stream)

    (OUT / "drive").mkdir()
    result = OUT / "drive/RESULT.json"
    record.save(result, record.transport.encoded({
        "passed": True, "registered_assignments": 16, "layouts": outcomes,
        "counts": totals, "matched_physical_layouts": matched, "new_physical_steps": 0,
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
