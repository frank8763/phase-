"""Report audited timing-dependent outcomes under the fixed A1 perturbation."""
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
OUT = RUNS / "v2449_phase_transfer_timing_report"
RETIME = RUNS / "v2448_phase_transfer_earlier_pair"
WAVE = "phase-v2449-phase-transfer-timing-report"
RETIME_WAVE = "phase-v2448-phase-transfer-earlier-pair"
REPORT = ROOT / "docs/PHASE_A_PHASE_NOISE_TIMING_20261206.md"
FIGURE = ROOT / "docs/figures/phase_a_phase_noise_timing_20261206.png"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def figure(points):
    os.environ["MPLCONFIGDIR"] = str(OUT / "cache")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    matplotlib.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(7.4, 3.7), layout="constrained")
    base = {"stationary": ("#98452F", "x", "Stationary observation"),
            "active": ("#176B68", "o", "Active observation")}
    for arm, values in points.items():
        color, marker, label = base[arm]
        ax.scatter([row["seconds"] for row in values], [row["actor_m"] for row in values],
                   color=color, marker=marker, s=65, label=label, zorder=3)
    ax.axhline(.24353421020226934, color="#53657A", linestyle="--", label="Original prediction threshold")
    ax.set(xlabel="Recorded decision time (s)", ylabel="Causal actor clearance lower bound (m)",
           xticks=[37.5, 40., 42.5, 45.])
    ax.grid(color="#E6EBEF")
    ax.legend(loc="upper right", frameon=False, fontsize=9)
    assert not FIGURE.exists()
    fig.savefig(FIGURE, dpi=240, facecolor="white")
    plt.close(fig)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+2700
    while not (RETIME / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", RETIME_WAVE]).returncode == 0
        time.sleep(10)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(RETIME)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    verify = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase A1 fixed phase/seed transfer and preregistered timing comparison."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    files = [HERE / "report.py", once]

    def verified(path, tag):
        receipt = helper.receipt(tag)
        verify.bound_git(base, path, receipt)
        files.extend((path, receipt))
        return base.read(path)

    original = verified(RUNS / "v2446_a_phase_noise_transfer/ASSIGNMENTS.json",
                        "phase-v2446-a-phase-noise-transfer-summary")
    earlier = verified(RETIME / "ASSIGNMENTS.json", RETIME_WAVE+"-summary")
    raw = verified(RUNS / "v2447_phase_transfer_causal_timing/drive/RESULT.json",
                   "phase-v2447-phase-transfer-causal-timing-readout")
    points = {}
    for case in raw["cases"]:
        points[case["arm"]] = []
        for root in case["rows"]:
            action = next(item for item in root["actions"] if item["pulse_native"] == 3400)
            points[case["arm"]].append({"seconds": root["native_tick"]*.01, "actor_m": action["actor_m"],
                                       "actor_evaluator_m": action["offline_actor_clearance_m"],
                                       "static_m": action["static_m"], "admitted": action["admitted"]})
    for arm in ("stationary", "active"):
        if earlier[arm]["classification"] in ("arrival", "safety_refusal", "other_nonarrival"):
            scope = RETIME / arm / "visible_crossing_A/NAVIGATE/drive"
            tag = RETIME_WAVE+f"-{arm}-physical"
            for check in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"):
                assert verified(scope / f"{check}.json", tag)["passed"]
            assert verified(scope / "PREFIX_AUDIT.json", tag)["same_measured_prefix_native"] >= 3750
    figure(points)
    with REPORT.open("x") as stream:
        print("# Timing of the safe commitment under the fixed A1 perturbation\n", file=stream)
        print("The A1 scene used phase advanced by 2 seconds and new seed 10060105. Both observation "
              "arms share each condition's full reset, measured first packet, rules and 3,400-step long action. "
              "The 37.5 s developmental intervention was selected after screening the original 40.0 s recordings.\n",
              file=stream)
        print("![Measured-root causal clearance bounds](figures/phase_a_phase_noise_timing_20261206.png)\n", file=stream)
        print("| Checkpoint (s) | Observation | Outcome | Physical steps | Terminal distance (m) |",
              "| ---: | --- | --- | ---: | ---: |", sep="\n", file=stream)
        for seconds, rows in ((40, original), (37.5, earlier)):
            for arm in ("stationary", "active"):
                row = rows[arm]
                value = f"{row['terminal_distance_m']:.3f}" if "terminal_distance_m" in row else "—"
                print(f"| {seconds:g} | {arm} | {row['classification'].replace('_', ' ')} | "
                      f"{row.get('physical_native', '—')} | {value} |", file=stream)
        print("\nThe saved-root screen evaluates finite times and includes the complete 2,200-step "
              "brake in each command. It does not interpolate a continuous safe interval. The "
              "phase and seed were changed jointly, and the original 40.0 s refusals remain "
              "separate in the research record. New formal assignments are zero.", file=stream)
    record.save(OUT / "drive/RESULT.json", record.transport.encoded({
        "original": original, "earlier": earlier, "clearance_samples": points,
        "new_physical_steps": 0, "new_formal_tasks": 0,
    }))
    helper.publish(base, "summary", OUT, [*files, REPORT, FIGURE])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
