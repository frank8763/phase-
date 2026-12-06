"""Assemble both static maps without losing any registered dispositions."""
from collections import Counter
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2687-two-static-layouts-paper"
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")
STATUS = {"strict_arrival": "Strict arrival", "safety_refusal": "Safety refusal", "other_nonarrival": "Bounded nonarrival",
          "technical_censor": "Technical censor", "unexecuted": "Unexecuted"}
LAYOUTS = {"North shifted-west opening": ("v2678_prospective_static_four_methods", "phase-v2678-prospective-static-four-methods"),
           "East offset approach bar": ("v2685_east_static_four_methods", "phase-v2685-east-static-four-methods")}
REPORT = ROOT / "docs/PHASE_TWO_PROSPECTIVE_STATIC_LAYOUTS_20261206.md"
PAPER = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"


def load(name):
    spec = importlib.util.spec_from_file_location(name, EXP / name / "dispatch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_for(unit, run):
    terminal = run / "QUEUE_EXIT"
    while not terminal.is_file():
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit])
        if active.returncode and not terminal.is_file():
            raise RuntimeError(f"{unit} has no owned terminal record")
        time.sleep(4)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    verify = load("v2417_a_uncertainty_attribution").verify_closed
    base = load("v2323_global_static_pair")
    helper = load("v2371_b_shifted_phase_pairs")
    binder = load("v2397_vertical_source_continuation")
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    rows = ["# Two prospective static system comparisons", "",
            "Both layouts used the same four configured methods, public geometry, reset state and noisy first lidar within each layout. "
            "Each new motion required an independent exact prediction and a full 2,200-step brake. "
            "The east map also required two reverse legs and shared measured-stopped cusp transitions. "
            "The route-guided RP-CCR method used its archived reverse action encoding on that map.", "",
            "| Layout | Method | Outcome | Terminal distance (m) | Heading error (rad) | Exact replay steps | Completed brake tails |",
            "|---|---|---|---:|---:|---:|---:|"]
    data, links = {}, []
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py")]
    for layout, (run, unit) in LAYOUTS.items():
        scope = RUNS / run
        wait_for(unit, scope)
        verify(scope)
        summary = scope / "SUMMARY/drive/RESULT.json"
        receipt = helper.receipt(unit + "-summary")
        binder.bound_git(base, summary, receipt)
        result = base.read(summary)
        assert result["independent_static_validation_slots"] == len(METHODS) and set(result["arms"]) == set(METHODS)
        sources.extend((summary, receipt))
        data[layout] = {"arms": result["arms"], "counts": dict(Counter(row["classification"] for row in result["arms"].values()))}
        for method in METHODS:
            row = result["arms"][method]
            status = STATUS[row["classification"]]
            if row["classification"] in ("technical_censor", "unexecuted"):
                rows.append(f"| {layout} | {method} | {status} | — | — | — | — |")
                continue
            drive = scope / method.lower() / "drive"
            arm = helper.receipt(f"{unit}-{method.lower()}-physical")
            for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"):
                path = drive / f"{name}.json"
                binder.bound_git(base, path, arm)
                assert base.read(path)["passed"]
                sources.append(path)
            sources.append(arm)
            assert row["bad_contacts"] == row["replay_error"] == 0 and row["stop_native"] == 2200
            rows.append(f"| {layout} | {method} | {status} | {row['terminal_distance_m']:.3f} | "
                        f"{row['terminal_heading_rad']:.3f} | {row['physical_steps']:,} | {len(row['executed_gears'])} |")
            links.append(f"- [{layout}, {method} archive]({base.read(arm)['release']})")
    east = data["East offset approach bar"]
    assert east["counts"] == {"other_nonarrival": 4}
    recovered = RUNS / "v2682_east_signed_reference_audit/drive/RESULT.json"
    recovery = helper.receipt("phase-v2682-east-signed-reference-audit-readout")
    binder.bound_git(base, recovered, recovery)
    assert base.read(recovered)["audited_observed_classification"] == "strict_arrival"
    sources.extend((recovered, recovery))
    rows.extend(("", "The separately audited east reference reached the goal at 0.298 m. All four method runs stopped without "
                 "reaching it. RP-CCR and MPPI executed part of the first reverse leg. RPP and DWA stopped during the first forward leg. "
                 "The favorable north outcome did not replicate on this signed layout. Each layout contributes four new validation slots. "
                 "The previously locked formal counts and the earlier held-out DWA success remain in the record.", "", *links, ""))

    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    with REPORT.open("x") as stream:
        stream.write("\n".join(rows))
    manuscript = PAPER.read_text()
    marker = "## 7. Discussion"
    assert manuscript.count(marker) == 1 and REPORT.name not in manuscript
    paragraph = ("On the prospectively registered east offset approach bar, the independently audited five-leg reference "
                 "reached the goal at 0.298 m. In the separately registered matched comparison from reset, all four configured "
                 "methods completed braking and ended as bounded nonarrivals. RP-CCR and MPPI executed portions of the initial "
                 "reverse leg. RPP and DWA stopped in the first forward leg. All recorded steps passed exact replay and the "
                 "independent safety and causal audits. The favorable north-map result is therefore limited to that map in these "
                 f"two validation comparisons. [Both endpoint tables and complete evidence](../../{REPORT.name})\n\n")
    PAPER.write_text(manuscript.replace(marker, paragraph + marker))
    output = OUT / "drive/RESULT.json"
    output.parent.mkdir()
    record.save(output, record.transport.encoded({"completed": True, "layouts": data, "new_physical_steps": 0,
                                                 "new_formal_assignments": 0}))
    wait_for("phase-v2686-signed-cusp-termination-diagnosis", RUNS / "v2686_signed_cusp_termination_diagnosis")
    receipt = helper.publish(base, "readout", OUT, [*sources, once, REPORT, PAPER])
    for path in (output, REPORT, PAPER):
        binder.bound_git(base, path, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
