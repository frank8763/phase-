"""Bind the final east conditional route and update the scoped paper."""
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
DRIVE = RUNS / "v2702_east_final_leg_physical/rp-ccr/drive"
PARENT = RUNS / "v2702_east_final_leg_physical"
WAVE = "phase-v2704-east-signed-completion-readout"
REPORT = ROOT / "docs/PHASE_EAST_CONDITIONAL_COMPLETION_20261206.md"
PAPER = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"
FIGURE = OUT / "drive/EAST_CONDITIONAL_COMPLETION.svg"


def load(name):
    spec = importlib.util.spec_from_file_location(name, EXP / name / "dispatch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_for(unit, scope):
    while not (scope / "QUEUE_EXIT").is_file():
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit])
        if active.returncode and not (scope / "QUEUE_EXIT").is_file():
            raise RuntimeError(f"{unit} has no owned terminal record")
        time.sleep(3)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_for("phase-v2702-east-final-leg-physical", PARENT)
    verify = load("v2417_a_uncertainty_attribution").verify_closed
    verify(PARENT)
    wait_for("phase-v2703-north-independent-actor-geometry", RUNS / "v2703_north_independent_actor_geometry")
    base = load("v2323_global_static_pair")
    helper = load("v2371_b_shifted_phase_pairs")
    binder = load("v2397_vertical_source_continuation")
    indexer = load("v2434_b_factorial_certificate")
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    original = helper.receipt("phase-v2702-east-final-leg-physical-physical")
    source = PARENT / "SOURCE_READBACK.json"
    result = DRIVE / "RESULT.json"
    audits = [DRIVE / f"{name}.json" for name in ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
    binder.bound_git(base, source, original)
    for path in (result, *audits):
        binder.bound_git(base, path, original)
        assert base.read(path)["passed"]
    row = base.read(result)
    assert row["classification"] == "strict_arrival" and row["termination"] == "final_leg_predicted_goal"
    assert row["terminal_distance_m"] <= .45 and row["terminal_heading_rad"] <= .15 and row["terminal_speed_m_s"] <= .03
    inherited = base.read(source)["files"]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    inputs = OUT / "INPUTS.json"
    files = {str(path.relative_to(ROOT)): binder.digest(record, path) for path in (source, result, *audits)}
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    index = indexer.indexed_members(base, original, token)
    for name in ("SETUP.json", "NATIVE_TRACE.npz"):
        path = DRIVE / "vehicle" / name
        key = str(path.relative_to(ROOT))
        assert binder.digest(record, path) == index[key]
        files[key] = index[key]
    record.save(inputs, record.transport.encoded(files))
    sources = [source, result, *audits, original, once, inputs, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "render.py"))]
    (OUT / "drive").mkdir()
    unit = WAVE + "-render"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "render.py")], check=True)
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "render.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    counts = {"strict_arrival": 1, "safety_refusal": 0, "other_nonarrival": 0, "technical_censor": 0, "unexecuted": 0}
    motion = row["motion_native"]
    final_motion = row["executed_gears"][-1]["motion_native"]
    text = ["# East signed-route conditional completion", "",
            "This is a conditional continuation from the east offset approach bar static comparison. "
            "The exact measured prefix and each earlier signed gear transition were reproduced before the final-leg proposals. "
            "The final RP-CCR leg used the original route-guided proposal, exact admission predictor and complete 2,200-step brake.", "",
            "| Field | Observed value |", "|---|---:|",
            f"| Total physical steps | {row['physical_steps']:,} |",
            f"| Motion steps | {motion:,} |",
            f"| Terminal distance (m) | {row['terminal_distance_m']:.6f} |",
            f"| Terminal heading error (rad) | {row['terminal_heading_rad']:.6f} |",
            f"| Minimum actual clearance (m) | {row['minimum_clearance_m']:.6f} |",
            f"| Solver calls on the final leg | {row['solver_calls']} |", "",
            "The route completed its fifth forward segment and the complete stop without bad contacts. Full-state replay and both independent audits passed. The stopped endpoint met the strict position, heading and speed criteria. The earlier four-method comparison retains its original four bounded nonarrivals.", "",
            f"![Measured east conditional route and progress](../{FIGURE.relative_to(ROOT)})", ""]
    REPORT.write_text("\n".join(text))
    manuscript = PAPER.read_text()
    marker = "## 7. Discussion"
    assert manuscript.count(marker) == 1 and REPORT.name not in manuscript
    paragraph = ("A separate conditional continuation on the east signed route reproduced the four earlier stopped gear entries, "
                 f"then executed {final_motion:,} forward native steps and a complete brake under the original supervisor. "
                 f"The final measured distance was {row['terminal_distance_m']:.3f} m and the continuation met the strict stopped goal. "
                 "All recorded steps passed exact replay and independent physical and causal audits. The route-specific continuation used previously selected same-gear corrections and is outside the two-map four-method denominator. "
                 f"[Conditional endpoint evidence](../../{REPORT.name})\n\n"
                 f"![Conditional east route](../../../{FIGURE.relative_to(ROOT)})\n\n"
                 "**Figure 8.** Measured forward and reverse segments are colored by gear. Dashed tails are complete stops. The dotted line marks the positional arrival limit.\n\n")
    PAPER.write_text(manuscript.replace(marker, paragraph + marker))
    output = OUT / "drive/RESULT.json"
    record.save(output, record.transport.encoded({"completed": True, "classification_counts": counts,
                                                  "terminal": row, "new_physical_steps": 0, "new_solver_calls": 0,
                                                  "new_formal_assignments": 0}))
    publication = helper.publish(base, "readout", OUT, [*sources, console, REPORT, PAPER, FIGURE, FIGURE.with_suffix(".png")])
    for path in (output, REPORT, PAPER, FIGURE, FIGURE.with_suffix(".png")):
        binder.bound_git(base, path, publication)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
