"""Bind archived static comparisons and publish the scoped paper result."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import importlib.util
import os
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PARENT = RUNS / "v2678_prospective_static_four_methods"
REFERENCE = RUNS / "v2674_prospective_braked_reference_screen/north_shifted_west_opening/REFERENCE/drive/vehicle"
PRIOR_WAVE = "phase-v2678-prospective-static-four-methods"
WAVE = "phase-v2680-prospective-static-paper"
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")
STATUS = {"strict_arrival": "Strict arrival", "safety_refusal": "Safety refusal",
          "other_nonarrival": "Bounded nonarrival", "technical_censor": "Technical censor", "unexecuted": "Unexecuted"}
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")
REPORT = ROOT / "docs/PHASE_PROSPECTIVE_STATIC_FOUR_METHODS_20261206.md"
PAPER = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"
FIGURE = OUT / "drive/PROSPECTIVE_STATIC_COMPARISON.svg"


def load(name):
    path = EXP / name / "dispatch.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_for(unit, terminal):
    while not terminal.is_file():
        running = subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit], check=False)
        if running.returncode and not terminal.is_file():
            raise RuntimeError(f"{unit} has no active owner or terminal record")
        time.sleep(2)


def render():
    unit = WAVE + "-render"
    ctl = ["systemctl", "--user"]
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "render.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        (OUT / "OWNED_CHILD").write_text(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", unit], check=False).returncode == 0:
        time.sleep(2)
    console = OUT / "render.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    return console


def paper(arms, reference_release):
    counts = Counter(row["classification"] for row in arms.values())
    outcomes = ", ".join(f"{counts[key]} {value.lower()}" for key, value in STATUS.items())
    context = ("The four candidates started from the same measured zero state, compiled static scene and first noisy lidar packet. "
               "They shared the public route, nine motion durations up to 3,400 native steps, a 24,000-step motion cap, "
               "the original prediction and physical clearance gates and a complete 2,200-step brake. "
               "RP-CCR used route-guided candidates and the independent exact predictor. RPP and signed DWA queried once per decision. "
               "MPPI queried up to twelve times and selected the first admitted proposal.")
    scope = ("This wave adds four validation assignments on one prospectively registered map in the same arena family. "
             "The older locked formal denominator is unchanged. The comparison evaluates the configured systems under the shared supervisor. "
             "The earlier held-out DWA arrival and the original censored and unexecuted slots remain in the record. "
             "The study still requires cross-map replication and separate mechanism comparisons with matched input and compute budgets "
             "to support an overall advantage claim.")
    lines = ["# Four-method static comparison on the north shifted-west opening", "", context, "",
             "| Method | Outcome | Stopped distance (m) | Heading error (rad) | Minimum actual clearance (m) | Exact replay steps | Native solver calls |",
             "|---|---|---:|---:|---:|---:|---:|"]
    links = [f"- [Independent reference archive]({reference_release})"]
    for method, row in arms.items():
        lines.append(f"| {method} | {STATUS[row['classification']]} | {row['terminal_distance_m']:.6f} | "
                     f"{row['terminal_heading_rad']:.6f} | {row['minimum_clearance_m']:.6f} | "
                     f"{row['physical_steps']:,} | {row['solver_calls']} |")
        links.append(f"- [{method} physical archive]({row['release']})")
    lines.extend(("", f"Outcomes by recorded class were {outcomes}. All four completed the full stop, "
                  "had zero bad contacts and passed exact full-state replay and the independent physical and causal audits.",
                  "", scope, "", *links, "", f"![Goal distance and final pose](../{FIGURE.relative_to(ROOT)})", ""))
    with REPORT.open("x") as stream:
        stream.write("\n".join(lines))

    marker = "## 7. Discussion"
    manuscript = PAPER.read_text()
    assert manuscript.count(marker) == 1 and FIGURE.stem not in manuscript
    result = (f"On the prospectively registered north shifted-west opening, RP-CCR reached the strict stopped goal "
              f"at {arms['RP-CCR']['terminal_distance_m']:.3f} m. RPP, DWA and MPPI each completed the brake "
              "after failing to return further forward progress and remained outside the strict goal. "
              "The four arms shared the measured reset and first lidar packet, public route, motion durations and original safety gates. "
              "All four passed full-state replay and the independent physical and causal audits. The four validation slots "
              "are separate from the earlier formal denominator. The result supports a conditional static system comparison "
              f"on this map. [Complete outcomes and method budgets](../../{REPORT.name})\n\n"
              f"![Measured static progress and stopped pose](../../../{FIGURE.relative_to(ROOT)})\n\n"
              "**Figure 7.** Solid curves show forward motion and dashed curves show complete braking. Dotted lines mark the "
              "registered position and heading limits. Strict arrival also requires the original stopped-speed criterion.\n\n")
    PAPER.write_text(manuscript.replace(marker, result + marker))


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_for(PRIOR_WAVE, PARENT / "QUEUE_EXIT")
    load("v2417_a_uncertainty_attribution").verify_closed(PARENT)
    base = load("v2323_global_static_pair")
    helper = load("v2371_b_shifted_phase_pairs")
    binder = load("v2397_vertical_source_continuation")
    indexer = load("v2434_b_factorial_certificate")
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    summary = PARENT / "SUMMARY/drive/RESULT.json"
    summary_receipt = helper.receipt(PRIOR_WAVE + "-summary")
    binder.bound_git(base, summary, summary_receipt)
    raw = base.read(summary)
    assert raw["independent_static_validation_slots"] == len(METHODS) and set(raw["arms"]) == set(METHODS)
    sources = [summary, summary_receipt, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "render.py"))]
    files = {}

    def bind_tape(tape, receipt, names):
        index = indexer.indexed_members(base, receipt, token)
        for name in names:
            path = tape / name
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[relative]
            files[relative] = index[relative]
        sources.append(receipt)
        return str(tape.relative_to(ROOT))

    zero = helper.receipt("phase-v2674-prospective-braked-reference-screen-north-shifted-west-opening-native-zero")
    reference = helper.receipt("phase-v2675-prospective-braked-reference-physical-north-shifted-west-opening-physical")
    sources.append(reference)
    reset_names = ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb")
    anchor = bind_tape(REFERENCE, zero, reset_names)
    arms = {}
    for method in METHODS:
        row = dict(raw["arms"][method])
        scope = PARENT / method.lower() / "drive"
        receipt = helper.receipt(f"{PRIOR_WAVE}-{method.lower()}-physical")
        for path in (scope / "RESULT.json", *(scope / f"{name}.json" for name in AUDITS)):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
            sources.append(path)
        assert row == {**base.read(scope / "RESULT.json"), "release_id": base.read(receipt)["release_id"]}
        assert row["stop_native"] == 2200 and row["bad_contacts"] == row["replay_error"] == 0
        arrived = row["terminal_distance_m"] <= .45 and row["terminal_heading_rad"] <= .15 and row["terminal_speed_m_s"] <= .03
        assert (row["classification"] == "strict_arrival") == arrived
        row["tape"] = bind_tape(scope / "vehicle", receipt, (*reset_names, "NATIVE_TRACE.npz"))
        row["release"] = base.read(receipt)["release"]
        arms[method] = row

    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    inputs = OUT / "INPUTS.json"
    record.save(inputs, record.transport.encoded({"files": files, "reference": anchor, "arms": arms}))
    (OUT / "drive").mkdir()
    console = render()
    result = OUT / "drive/RESULT.json"
    assert base.read(result)["passed"]
    paper(arms, base.read(reference)["release"])
    wait_for("phase-v2679-signed-reference-motion-budget", RUNS / "v2679_signed_reference_motion_budget/QUEUE_EXIT")
    published = helper.publish(base, "readout", OUT, [*sources, once, inputs, console, OUT / "OWNED_CHILD", REPORT, PAPER,
                                                     FIGURE, FIGURE.with_suffix(".png")])
    for path in (result, REPORT, PAPER, FIGURE, FIGURE.with_suffix(".png")):
        binder.bound_git(base, path, published)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
