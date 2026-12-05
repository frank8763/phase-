"""Verify figure inputs and publish only after the live experiment closes."""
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
OUT = RUNS / "v2412_matched_dynamic_figure"
CURRENT = RUNS / "v2411_static_tracking_reserve_trial"
UNIT = "phase-v2411-static-tracking-reserve"
WAVE = "phase-v2412-matched-dynamic-figure"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    transport = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transport.OUT, transport.HERE, transport.WAVE = OUT, HERE, WAVE
    transport.configure(base, helper)
    base.record.transport.api = base.transport_api
    expected = {RUNS / "v2409_joint_and_reference_readout/drive/RESULT.json":
                "phase-v2409-joint-reference-readout-summary"}
    for case in ("minus30", "plus30"):
        expected[RUNS / "v2390_dense_causal_prospective" / case / "PAIR/drive/RESULT.json"] = f"phase-v2390-dense-causal-{case}-comparison"
    receipts = []
    for path, tag in expected.items():
        receipt = helper.receipt(tag)
        transport.bound_git(base, path, receipt)
        receipts.append(receipt)
    conda = Path("/home/linghu/miniconda3/envs/mk_mujoco/bin/python")
    env = {**os.environ, "MPLCONFIGDIR": str(OUT / "mplcache")}
    subprocess.run([str(conda), "-B", str(HERE / "plot.py")], env=env, timeout=90, check=True)
    deadline = time.monotonic()+9000
    while not (CURRENT / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", UNIT]).returncode == 0
        time.sleep(10)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    children = CURRENT / "OWNED_CHILD"
    if children.is_file():
        for line in children.read_text().splitlines():
            unit, pid, ticks, previous = line.split()
            path = Path("/proc") / pid / "stat"
            if path.is_file():
                assert boot != previous or path.read_text().rsplit(")",1)[1].split()[19] != ticks, unit
    figure = ROOT / "docs/figures/phase_paired_dynamic_transfer_20261206.png"
    caption = ROOT / "docs/PHASE_PAIRED_DYNAMIC_TRANSFER_FIGURE_20261206.md"
    helper.publish(base, "readout", OUT, [figure, caption, *expected, *receipts,
                   OUT / "QUEUE.once", HERE / "plot.py", HERE / "dispatch.py"])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
