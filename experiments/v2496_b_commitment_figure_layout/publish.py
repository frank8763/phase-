"""Verify and archive the revised placement of the figure legend."""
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
WAVE = "phase-v2496-b-commitment-figure-layout"
PARENT = RUNS / "v2495_b_rpp_equal_opportunity_report"
UNIT = "phase-v2495-b-rpp-equal-opportunity-report"
FIGURE = ROOT / "docs/figures/phase_b_same_command_commitment_v2_20261206.png"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 3660
    marker = PARENT / "QUEUE_EXIT"
    while not marker.is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", UNIT]).returncode == 0
        time.sleep(8)

    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")

    source = [once, HERE / "plot.py", HERE / "publish.py", FIGURE]
    parent_receipt = helper.receipt("phase-v2493-b-controlled-commitment-paper-readout")
    parent_result = RUNS / "v2493_b_controlled_commitment_paper/drive/RESULT.json"
    binder.bound_git(base, parent_result, parent_receipt)
    assert base.read(parent_result)["paired_physical_contrast"]
    summary = RUNS / "v2492_b_same_command_short_physical/SUMMARY/drive/RESULT.json"
    decisions = RUNS / (
        "v2492_b_same_command_short_physical/plus30/visible_crossing_B/matched/drive/NATIVE_DECISIONS.jsonl"
    )
    for path, tag in (
        (summary, "phase-v2492-b-same-command-short-physical-summary"),
        (decisions, "phase-v2492-b-same-command-short-physical-matched-physical"),
    ):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))

    rebuilt = OUT / "VERIFY_RENDER.png"
    conda = Path("/home/linghu/miniconda3/envs/mk_mujoco/bin/python")
    env = {**os.environ, "MPLCONFIGDIR": str(OUT / "mplcache")}
    subprocess.run([str(conda), "-B", str(HERE / "plot.py"), str(summary), str(decisions), str(rebuilt)],
                   env=env, timeout=90, check=True)
    assert binder.digest(record, rebuilt) == binder.digest(record, FIGURE)
    (OUT / "drive").mkdir()
    result = OUT / "drive/RESULT.json"
    record.save(result, record.transport.encoded({
        "passed": True, "figure": str(FIGURE.relative_to(ROOT)), "new_physical_steps": 0,
        "figure_sha256": binder.digest(record, FIGURE), "reproduced_exact_png_bytes": True,
    }))
    receipt = helper.publish(base, "readout", OUT, [*source, parent_result, parent_receipt])
    binder.bound_git(base, FIGURE, receipt)
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
