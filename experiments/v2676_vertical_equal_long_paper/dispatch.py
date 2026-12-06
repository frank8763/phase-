"""Bind archived paired traces, then render and publish the scoped comparison."""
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
PARENT = RUNS / "v2671_vertical_equal_long_four_methods"
ROOT_TRACES = RUNS / "v2599_vertical_native_matched_commitment"
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")
LABELS = {"strict_arrival": "Strict arrival", "safety_refusal": "Safety refusal", "other_nonarrival": "Bounded nonarrival",
          "technical_censor": "Technical censor", "unexecuted": "Unexecuted"}
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")
WAVE = "phase-v2676-vertical-equal-long-paper"
PRIOR_WAVE = "phase-v2671-vertical-equal-long-four-methods"
REPORT = ROOT / "docs/PHASE_VERTICAL_EQUAL_LONG_COMPARISON_20261206.md"
MANUSCRIPT = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def plot(ctl):
    unit = WAVE + "-render"
    command = str(EXP / "phase_cpu_partition/launch.sh")
    subprocess.run([command, "4", unit, "240s", "/home/linghu/miniconda3/envs/mk_mujoco/bin/python",
                    "-B", str(HERE / "render.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    process = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and process.is_file():
        ticks = process.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        (OUT / "OWNED_CHILD").write_text(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "render.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    return console


def write_paper(result):
    counts = result["counts"]
    report = ["# Four-method dynamic continuation with the same commitment opportunities", "",
              "Within each actor phase, the methods reproduced the same measured prefix and operated under the common original prediction and braking gates.",
              "All methods could choose among the same nine motion durations, up to 3,400 native steps, with a complete 2,200-step brake.",
              "RP-CCR used route-guided profiles from a production-like proposal allocator and the separate exact admission predictor.",
              "RPP and signed DWA had one native query per decision. MPPI used at most twelve, selecting the first admitted reply.",
              "These are two conditions in one development layout. No formal or unseen-layout assignments were added.", "",
              "| Phase | Method | Disposition | New motion steps | Terminal distance (m) | Exact replay steps |",
              "|---|---|---|---:|---:|---:|"]
    links = []
    for phase, methods in result["phases"].items():
        for method, row in methods.items():
            status = LABELS[row["classification"]]
            if "vehicle" in row:
                report.append(f"| {phase.title()} | {method} | {status} | {row['motion_native']:,} | "
                              f"{row['terminal_distance_m']:.3f} | {row['physical_steps']:,} |")
                links.append(f"- [{phase.title()} {method} physical archive]({row['release']})")
            else:
                report.append(f"| {phase.title()} | {method} | {status} | — | — | — |")
    report.extend(("", "The original 800-step development scope and historical technical censors remain separate.",
                   "Full lines indicate forward execution and dashed lines show the final complete brake.",
                   "The dotted line is the 0.45 m positional arrival limit. A strict arrival also satisfies heading, stopped speed, and the audits.",
                   "", *links, "",
                   "![Goal distance after each measured phase-specific stop](../runs/v2676_vertical_equal_long_paper/drive/VERTICAL_EQUAL_LONG_COMPARISON.svg)", ""))
    with REPORT.open("x") as stream:
        stream.write("\n".join(report))
    figures = "## 7. Discussion"
    text = MANUSCRIPT.read_text()
    assert text.count(figures) == 1 and "VERTICAL_EQUAL_LONG_COMPARISON" not in text
    paragraph = (
        "We subsequently gave the four methods the same commitment opportunities in two actor phases of the same "
        "dynamic corridor. Within each phase, every audited arm reproduced the measured stopped prefix. At each "
        "decision, the common predictor evaluated a proposed forward segment up to 3,400 native steps followed by "
        "the complete 2,200-step brake. RP-CCR used route-guided profiles and an approximate proposal allocator. "
        "A separate exact predictor made the admission decision. RPP and DWA queried once at each decision, "
        "while MPPI could make up to twelve queries and take the first admitted reply. "
        f"The eight slots yielded {counts['strict_arrival']} strict arrivals, {counts['safety_refusal']} safety refusals, "
        f"{counts['other_nonarrival']} bounded nonarrivals, {counts['technical_censor']} technical censors and "
        f"{counts['unexecuted']} unexecuted slots. "
        "The result is a conditional development comparison on one corridor. It adds zero formal assignments. "
        "[Complete endpoint table and archives](../../PHASE_VERTICAL_EQUAL_LONG_COMPARISON_20261206.md)\n\n"
        "![Goal distance from the measured shared stops](../../../runs/v2676_vertical_equal_long_paper/drive/VERTICAL_EQUAL_LONG_COMPARISON.svg)\n\n"
        "**Figure 6.** Measured goal distance in each actor phase. Solid traces show forward execution and "
        "dashed traces show complete braking. The dotted line marks the positional arrival limit. A circle marks a strict arrival.\n\n")
    MANUSCRIPT.write_text(text.replace(figures, paragraph + figures))


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    ctl = ["systemctl", "--user"]
    while not (PARENT / "QUEUE_EXIT").is_file():
        if subprocess.run([*ctl, "is-active", "--quiet", PRIOR_WAVE]).returncode:
            raise RuntimeError("The dynamic comparison has no active owner or terminal result")
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    summary = PARENT / "SUMMARY/drive/RESULT.json"
    final_receipt = helper.receipt(PRIOR_WAVE + "-summary")
    binder.bound_git(base, summary, final_receipt)
    raw = base.read(summary)
    assert raw["new_formal_assignments"] == 0 and len(raw["arms"]) == 8
    sources = [summary, final_receipt, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "render.py"))]
    files, anchors, arms = {}, {}, {}

    def index_tape(folder, receipt):
        index = indexer.indexed_members(base, receipt, token)
        for name in ("SETUP.json", "NATIVE_TRACE.npz", "SENSORS.json.gz", "CONTACTS.json.gz"):
            file = folder / name
            relative = str(file.relative_to(ROOT))
            assert binder.digest(record, file) == index[relative]
            files[relative] = index[relative]
        sources.append(receipt)
        return str(folder.relative_to(ROOT))

    for phase, length in (("east", 17315), ("west", 12515)):
        origin = ROOT_TRACES / f"{phase}-rp-ccr/drive"
        anchor_receipt = helper.receipt(f"phase-v2599-vertical-native-matched-commitment-{phase}-rp-ccr-physical")
        anchors[phase] = {"native": length, "vehicle": index_tape(origin / "vehicle", anchor_receipt)}
        for method in METHODS:
            label = f"{phase}-{method.lower()}"
            row = dict(raw["arms"][label])
            assert row["classification"] in LABELS
            arms[label] = row
            if row["classification"] in ("technical_censor", "unexecuted"):
                continue
            arm_receipt = helper.receipt(f"{PRIOR_WAVE}-{label}-physical")
            scope = PARENT / label / "drive"
            for path in (scope / "RESULT.json", *(scope / f"{name}.json" for name in AUDITS)):
                binder.bound_git(base, path, arm_receipt)
                assert base.read(path)["passed"]
                sources.append(path)
            assert row["passed"] and row["bad_contacts"] == row["replay_error"] == 0
            assert row["matched_prefix_native"] == length and row["stop_native"] == 2200
            assert base.read(scope / "CAUSAL_AUDIT.json")["maximum_actor_coverage_gap_m"] <= 1e-7
            row["vehicle"] = index_tape(scope / "vehicle", arm_receipt)
            row["release"] = base.read(arm_receipt)["release"]

    once, inputs = OUT / "QUEUE.once", OUT / "PLOT_INPUTS.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    record.save(inputs, record.transport.encoded({"files": files, "anchors": anchors, "arms": arms}))
    output = OUT / "drive"
    output.mkdir()
    console = plot(ctl)
    result = output / "RESULT.json"
    write_paper(base.read(result))
    for unit in ("phase-v2673-prospective-signed-geometry", "phase-v2674-prospective-braked-reference-screen",
                 "phase-v2675-prospective-braked-reference-physical"):
        while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
            time.sleep(5)
    svg, png = (output / f"VERTICAL_EQUAL_LONG_COMPARISON.{extension}" for extension in ("svg", "png"))
    published = helper.publish(base, "readout", OUT, [*sources, once, inputs, console, OUT / "OWNED_CHILD",
                                                       REPORT, MANUSCRIPT, svg, png])
    for path in (result, REPORT, MANUSCRIPT, svg, png):
        binder.bound_git(base, path, published)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
