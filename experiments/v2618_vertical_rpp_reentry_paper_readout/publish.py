"""Publish the new local RPP contrast with its exact two-arm receipts."""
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
PHYSICAL = RUNS / "v2616_vertical_rpp_reentry_physical_pair"
SCREEN = RUNS / "v2615_vertical_rpp_reentry_native_pair"
CURRENT = RUNS / "v2617_vertical_rpp_reentry_stopped_pair"
WAVE = "phase-v2618-vertical-rpp-reentry-paper-readout"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (CURRENT / "QUEUE_EXIT").is_file():
        state = subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                                "phase-v2617-vertical-rpp-reentry-stopped-pair.service"])
        if state.returncode:
            break
        time.sleep(10)

    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PHYSICAL, SCREEN):
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    figures = ROOT / "docs/PHASE_VERTICAL_NATIVE_MATCHED_COMMITMENT_20261206.md"
    manuscript = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"
    sources = [HERE / "PROTOCOL.md", HERE / "publish.py", figures, manuscript]
    bindings = {}

    def bind(tag, files):
        receipt = helper.receipt(tag)
        sources.extend((receipt, *files))
        for file in files:
            binder.bound_git(base, file, receipt)
        proof = base.read(receipt)
        bindings[tag] = {key: proof[key] for key in ("release_id", "release", "archive_sha256")}
        bindings[tag]["git"] = proof["git_readback"]["commit"]

    summary_path = PHYSICAL / "SUMMARY/drive/RESULT.json"
    qualification = SCREEN / "drive/RESULT.json"
    bind("phase-v2616-vertical-rpp-reentry-physical-pair-summary", [summary_path])
    bind("phase-v2615-vertical-rpp-reentry-native-pair-readout", [qualification])
    summary = base.read(summary_path)
    assert summary["new_formal_assignments"] == 0
    rows = {}
    for label in ("original", "rebuilt"):
        drive = PHYSICAL / label / "drive"
        files = [drive / (name + ".json") for name in (
            "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT", "DEPARTURE_DECISION")]
        bind(f"phase-v2616-vertical-rpp-reentry-physical-pair-{label}-physical", files)
        result, replay, physical, causal, trajectory, decision = (base.read(file) for file in files)
        assert result == summary["arms"][label] and result["classification"] == "other_nonarrival"
        assert all(row["passed"] for row in (result, replay, physical, causal, trajectory))
        assert result["matched_prefix_native"] == 18915 and result["physical_steps"] == replay["replay_native"] == 21515
        assert decision["matching_query"] and decision["matching_certificate"]
        assert result["motion_native"] == 400 and result["stop_native"] == 2200 and result["replay_error"] == 0.
        assert result["bad_contacts"] == 0 and causal["new_segment_actor_coverage_gap_m"] == 0.
        rows[label] = {**result, "motion_reserve_m": causal["new_segment_reserve_m"],
                       "native_command": decision["query"]["command"]}

    contrast = rows["rebuilt"]["measured_progress_m"] - rows["original"]["measured_progress_m"]
    assert f"{contrast:.6f}" in figures.read_text()
    assert all(f"{row['measured_progress_m']:.3f} m" in manuscript.read_text() for row in rows.values())
    result_path = OUT / "drive/RESULT.json"
    result_path.parent.mkdir()
    record.save(result_path, record.transport.encoded({
        "passed": True, "rows": rows, "goal_distance_reduction_difference_m": contrast,
        "new_formal_assignments": 0, "new_physical_steps": 0, "source_receipts": bindings}))
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    closure = helper.publish(base, "readout", OUT, [*sources, once])
    for path in (figures, manuscript, result_path):
        binder.bound_git(base, path, closure)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
