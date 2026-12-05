"""Publish the verified dense causal continuation results and figure."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2391_dense_causal_readout"
SHIFTED = ROOT / "runs/v2390_dense_causal_prospective"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+5400
    while not (SHIFTED / "QUEUE_EXIT").is_file():
        running = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2390-dense-causal.service"])
        assert running.returncode == 0 and time.monotonic()+300 < deadline
        time.sleep(10)
    assert (SHIFTED / "ASSIGNMENTS.json").is_file()
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    spec = importlib.util.spec_from_file_location("phase_v2391_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    record = base.record
    record.transport.api = base.transport_api
    python = "/home/linghu/miniconda3/envs/mk_mujoco/bin/python"
    unit = "phase-v2391-dense-figure"
    subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "4", unit, "90s", "/usr/bin/env",
                    f"MPLCONFIGDIR={OUT / 'matplotlib'}", python, "-B", str(HERE / "report.py")], check=True)
    ctl = ["systemctl", "--user"]
    pid = subprocess.check_output(ctl+["show", unit, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        (OUT / "OWNED_CHILD").write_text(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run(ctl+["is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    log = OUT / "REPORT.console"
    with log.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    report = ROOT / "docs/PHASE_DENSE_CAUSAL_CONTINUATION_20261206.md"
    figure = ROOT / "docs/figures/v2391_dense_causal_continuation.png"
    record.save(report, (OUT / "REPORT.md").read_bytes())
    if (OUT / figure.name).is_file():
        record.save(figure, (OUT / figure.name).read_bytes())
    archive = OUT / "SUMMARY"
    (archive / "drive").mkdir(parents=True, exist_ok=False)
    result = archive / "drive/RESULT.json"
    record.save(result, (OUT / "drive/RESULT.json").read_bytes())
    summary_receipt = ROOT / "runs/phase-v2390-dense-causal-summary-20261206-transport/REMOTE_CLOSURE.json"
    extra = [HERE / "dispatch.py", HERE / "report.py", report, *([figure] if figure.is_file() else []), result, log, SHIFTED / "ASSIGNMENTS.json"]
    if summary_receipt.is_file():
        extra.append(summary_receipt)
    with base.locks():
        record.sync(extra, "Add the prospective dense causal continuation comparison and figure")
        record.archive(archive, "phase-v2391-dense-causal-evidence-20261206", extra=extra)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
