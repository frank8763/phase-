"""Publish the verified result of one shared tracking recovery attempt."""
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
PHYSICAL = RUNS / "v2623_vertical_preentry_tracking_physical"
SCREEN = RUNS / "v2622_vertical_rpp_preentry_tracking"
WAVE = "phase-v2624-vertical-preentry-tracking-paper"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (PHYSICAL / "QUEUE_EXIT").is_file():
        state = subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                                "phase-v2623-vertical-preentry-tracking-physical.service"])
        if state.returncode:
            raise RuntimeError("The parent service has no terminal queue record")
        time.sleep(10)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PHYSICAL, SCREEN):
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    table = ROOT / "docs/PHASE_VERTICAL_NATIVE_MATCHED_COMMITMENT_20261206.md"
    manuscript = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"
    sources = [HERE / "PROTOCOL.md", HERE / "publish.py", table, manuscript]

    def bind(tag, files):
        receipt = helper.receipt(tag)
        sources.extend((receipt, *files))
        for file in files:
            binder.bound_git(base, file, receipt)
        receipt_data = base.read(receipt)
        return {key: receipt_data[key] for key in ("release_id", "release", "archive_sha256")}

    screen_path = SCREEN / "drive/RESULT.json"
    screen = base.read(screen_path)
    modeling = bind("phase-v2622-vertical-rpp-preentry-tracking-readout", [screen_path])
    drive = PHYSICAL / "drive"
    files = [drive / (name + ".json") for name in (
        "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
    physical = bind("phase-v2623-vertical-preentry-tracking-physical-physical", files + [drive / "TRACKING_BLOCKS.jsonl"])
    measured, replay, audit, causal, trajectory = (base.read(file) for file in files)
    assert all(row["passed"] for row in (measured, replay, audit, causal, trajectory))
    assert measured["stop_native"] == trajectory["full_stop_native"] == 2200
    assert measured["physical_steps"] == replay["replay_native"] == causal["physical_steps"]
    assert measured["replay_error"] == 0. and measured["bad_contacts"] == 0
    assert measured["new_formal_assignments"] == 0
    selected = screen["selected"]
    original = screen["original_shared_follower"]
    assert selected["strict_terminal"] and not original["proof"]["admitted"]

    common = (
        f"From the same archived post-retreat stop and public route, the original shared follower "
        f"had a modeled static clearance lower bound of {original['proof']['static_lower_m']:.3f} m. "
        f"The selected rear-axle tracker gave {selected['proof']['static_lower_m']:.3f} m against "
        f"the original 0.244 m prediction cutoff. "
        f"The single measured tracker arm executed {measured['motion_native']:,} forward steps and "
        f"the complete 2,200-step brake. It ended {measured['terminal_distance_m']:.3f} m from the goal, "
        f"with a heading error of {measured['terminal_heading_error_rad']:.3f} rad, and was classified "
        f"as {measured['classification'].replace('_', ' ')}. "
        f"The {measured['physical_steps']:,}-step trace passed exact replay and independent physical and causal audits. "
        f"This development arm uses a shared tracking proposal and adds zero formal assignments. "
    )
    original_table = table.read_text()
    original_manuscript = manuscript.read_text()
    assert original_manuscript.count("## 7. Discussion\n") == 1
    assert "## Qualified shared tracking recovery" not in original_table
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    table.write_text(original_table + "\n## Qualified shared tracking recovery\n\n" + common +
                     f"[Saved-root model contrast]({modeling['release']}) · [Measured trajectory and audits]({physical['release']})\n")
    manuscript.write_text(original_manuscript.replace(
        "## 7. Discussion\n", common +
        "[Shared tracker model comparison and measured recovery](../../PHASE_VERTICAL_NATIVE_MATCHED_COMMITMENT_20261206.md#qualified-shared-tracking-recovery)"
        "\n\n## 7. Discussion\n"))
    result = OUT / "drive/RESULT.json"
    result.parent.mkdir()
    record.save(result, record.transport.encoded({
        "passed": True, "measured": measured, "causal": causal,
        "modeling_receipt": modeling, "physical_receipt": physical,
        "new_physical_steps": 0, "new_formal_assignments": 0}))
    closure = helper.publish(base, "readout", OUT, [*sources, once])
    for path in (table, manuscript, result):
        binder.bound_git(base, path, closure)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
