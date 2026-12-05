"""Produce the article-ready A mechanism table from verified evidence."""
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
WAVE = "phase-v2462-a-mechanism-claim-readout"
PAPER = ROOT / "docs/PHASE_A_OBSERVATION_PATH_ATTRIBUTION_20261206.md"
FIGURE = ROOT / "docs/figures/phase_a_observation_path_attribution_20261206.png"
PARENT = RUNS / "v2461_a_observation_geometry_binding"
COLUMNS = (("stationary", "stationary"), ("stationary", "active"),
           ("active", "stationary"), ("active", "active"))
LABELS = {"p1-s06": "+1 s, 10060106", "p2-s06": "+2 s, 10060106",
          "p1-s07": "+1 s, 10060107", "p2-s07": "+2 s, 10060107"}


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def get_rows(certificate_result):
    table = []
    for cell in certificate_result["cells"]:
        for check in cell["comparisons"]:
            entries = {(r["path"], r["envelope"]): r for r in check["rows"]}
            assert tuple(entries) == COLUMNS
            table.append((cell["cell"], check["native"], entries))
    assert len(table) == 6 and certificate_result["archived_root_checks"] == 12
    return table


def draw(rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    fig, ax = plt.subplots(figsize=(9, 4.8), layout="constrained")
    colors = {"stationary": "#365d93", "active": "#aa4c28"}
    for i, (_, _, entries) in enumerate(rows):
        for path, position in (("stationary", -.14), ("active", .14)):
            margins = [entries[path, view]["actor_m"] for view in ("stationary", "active")]
            ax.plot([margins[0], margins[1]], [i + position, i + position], color=colors[path], lw=1.4)
            for view, value in zip(("stationary", "active"), margins, strict=True):
                mark = "o" if view == "stationary" else "s"
                fill = colors[path] if view == path else "white"
                ax.scatter(value, i + position, marker=mark, facecolor=fill, edgecolor=colors[path], s=48, zorder=3)
    ax.axvline(.24353421020226934, color="#444444", linestyle="--", linewidth=1)
    ax.set(yticks=range(len(rows)), yticklabels=[f"{LABELS[id_]}  |  {tick/100:g} s" for id_, tick, _ in rows],
           xlabel="Conservative actor clearance for the 3,400-step action and full stop (m)")
    ax.invert_yaxis()
    ax.grid(axis="x", color="#e5e5e5", lw=.8)
    ax.spines[["top", "right"]].set_visible(False)
    symbols = [
        Line2D([], [], color=colors["stationary"], label="Stationary-observation vehicle path"),
        Line2D([], [], color=colors["active"], label="Active-observation vehicle path"),
        Line2D([], [], linestyle="", marker="o", markerfacecolor="white", color="#444", label="Stationary actor envelope"),
        Line2D([], [], linestyle="", marker="s", markerfacecolor="white", color="#444", label="Active actor envelope"),
        Line2D([], [], color="#444", linestyle="--", label="Original prediction threshold"),
    ]
    ax.legend(handles=symbols, loc="lower center", bbox_to_anchor=(.5, 1.01), ncol=2, frameon=False, fontsize=9)
    with FIGURE.open("xb") as stream:
        fig.savefig(stream, format="png", dpi=190)
    plt.close(fig)


def write_table(rows, original, physical):
    admissible = {column: sum(entries[column]["numeric_gate_pass"] for _, _, entries in rows) for column in COLUMNS}
    with PAPER.open("x") as stream:
        print("# Active observation and planned vehicle motion on the A crossings\n", file=stream)
        print("Both observation arms begin from the same full reset and measured first packet within a "
              "condition. The active arm changes the early motion and the measurements it receives. "
              "The archived A1 results give four active-arm arrivals and four stationary-arm safety refusals. "
              "All eight complete 2,200-step braking tails, exact replays and independent audits.\n", file=stream)
        print("| A1 phase and seed | Decision time | Stationary path/stationary envelope | Stationary path/active envelope | "
              "Active path/stationary envelope | Active path/active envelope |",
              "| --- | ---: | ---: | ---: | ---: | ---: |", sep="\n", file=stream)
        for cell, tick, entries in rows:
            formatted = []
            for key in COLUMNS:
                item = entries[key]
                value = f"{item['actor_m']:.4f}"
                formatted.append(f"**{value}**" if item["numeric_gate_pass"] else value)
            print(f"| {LABELS[cell]} | {tick/100:g} s | " + " | ".join(formatted) + " |", file=stream)
        print("\nValues are conservative actor clearances in metres. Bold marks a numerical pass through "
              "every original gate, including the 0.243534 m prediction floor. The two diagonal columns "
              "reconstruct the original live scores exactly. The other columns exchange only the "
              "same-time actor envelope while keeping the original vehicle path and its static, "
              "terminal-pose and actuator checks. Open markers show those substitutions. All source "
              "envelopes contain the observed actor trajectory over the evaluated horizon. "
              "The substituted envelopes are offline evidence.\n", file=stream)
        print(f"Across the six jointly measured checkpoints, the original stationary and active certificates "
              f"pass {admissible[COLUMNS[0]]}/6 and {admissible[COLUMNS[3]]}/6. Applying the active envelope "
              f"to the stationary path passes {admissible[COLUMNS[1]]}/6. Applying the stationary envelope "
              f"to the active path passes {admissible[COLUMNS[2]]}/6. These are deterministic checkpoint "
              "comparisons within four controlled development conditions.\n", file=stream)
        print(f"![A1 actor-envelope and vehicle-path attribution](figures/{FIGURE.name})\n", file=stream)
        print("## Second start at the registered 30-second decision\n", file=stream)
        print("| Phase advance | Arm | Actor clearance (m) | Recorded steps | Final distance (m) | Audited physical endpoint |",
              "| ---: | --- | ---: | ---: | ---: | --- |", sep="\n", file=stream)
        before = {row["arm"]: row for row in original["cases"]}
        for arm, later in physical["arms"].items():
            first = before[arm]
            for shift, bound, steps, distance, outcome in (
                (0, first["live_actor_bound_m"], first["physical_native"], first["terminal_distance_m"],
                 first["recovered_physical_outcome"]),
                (1, later["decisions"][0]["certificate"]["actor_m"], later["actual_native"], later["terminal_distance_m"],
                 later["recovered_physical_classification"]),
            ):
                print(f"| +{shift} s | {arm} | {bound:.6f} | {steps:,} | {distance:.6f} | {outcome.replace('_',' ')} |", file=stream)
        print("\nAt the second start the sensing seed is fixed at 10060001. The original technical censors "
              "remain in their ledgers. Both supplements use the original complete recordings and produce "
              "zero new vehicle steps. These experiments support a mechanism claim for the tested "
              "periodic crossings. A whole-algorithm ranking requires a shared dynamic task pool and "
              "full online baseline runs. Formal assignment counts are unchanged.", file=stream)
    return {f"{path}_path_{view}_envelope": count for (path, view), count in admissible.items()}


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 1400
    while not (PARENT / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
            "phase-v2461-a-observation-geometry-binding"]).returncode == 0
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Verified A-crossing mechanism table and publication figure."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, HERE / "report.py"]

    def bind(relative, tag):
        result = RUNS / relative / "drive/RESULT.json"
        receipt = helper.receipt(tag)
        binder.bound_git(base, result, receipt)
        source.extend((result, receipt))
        return base.read(result)

    physical = bind("v2460_a_second_start_causal_binding", "phase-v2460-a-second-start-causal-binding-readout")
    original = bind("v2444_a_two_start_results", "phase-v2444-a-two-start-results-readout")
    crossed = bind("v2455_a_causal_phase_seed_final_readout", "phase-v2455-a-causal-phase-seed-final-readout-summary")
    attributed = bind(PARENT.name, "phase-v2461-a-observation-geometry-binding-readout")
    assert crossed["new_formal_tasks"] == physical["new_formal_tasks"] == attributed["new_formal_tasks"] == 0
    assert len(crossed["cells"]) == 4 and physical["passed"] and attributed["passed"]
    rows = get_rows(attributed)
    draw(rows)
    counts = write_table(rows, original, physical)
    (OUT / "drive").mkdir()
    record.save(OUT / "drive/RESULT.json", record.transport.encoded({
        "numeric_gate_passes_in_six_common_checkpoints": counts, "new_physical_steps": 0,
        "new_formal_tasks": 0, "physical_endpoints_recovered_in_v2460": physical["arms"],
    }))
    helper.publish(base, "readout", OUT, [*source, PAPER, FIGURE])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
