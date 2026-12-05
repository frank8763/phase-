"""Freeze and close the paired forecast readout on the exact V2386 grid."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / "v2387_shifted_periodic_forecasts"
PRIOR = RUNS / "v2386_shifted_time_length_screen"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    spec = importlib.util.spec_from_file_location("phase_v2387_service", ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.WAVE = "phase-v2387-shifted-periodic"
    base = helper.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "0"
    receipt = helper.receipt("phase-v2386-shifted-time-length-grid")
    history = base.read(receipt)
    assert history["verified_members"] > 0
    inputs = [PRIOR / name for name in ("INPUTS.json", "drive/RESULT.json")]
    for path in inputs:
        digest = history["git_readback"]["files"][str(path.relative_to(ROOT))]
        assert record.transport.sha(path.read_bytes()) == digest
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    deps = ROOT / "experiments"
    source = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "screen.py")] + [receipt, *inputs]
    source += [deps / name for name in ("v2361_crossing_periodic_constraint_tube/tube.py", "v2386_shifted_time_length_screen/screen.py",
        "v2385_shifted_certificates_attribution/screen.py", "v2382_shifted_crossing_pairs/run.py")]
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(source, "Freeze both periodic forecast evaluations of the same shifted grid")
        record.save(proof, record.transport.encoded(record.readback(source)))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    unit = "phase-v2387-shifted-periodic-screen"
    try:
        env = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", unit, "240s", *env], check=True)
        ctl = ["systemctl", "--user"]
        pid = subprocess.check_output(ctl+["show", unit, "-p", "MainPID", "--value"], text=True).strip()
        stat = Path(f"/proc/{pid}/stat")
        if pid.isdecimal() and stat.is_file():
            ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            (OUT / "OWNED_CHILD").write_text(f"{unit} {pid} {ticks} {boot}\n")
        while subprocess.run(ctl+["is-active", "--quiet", unit]).returncode == 0:
            time.sleep(2)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    log = OUT / "SERVICE.console"
    with log.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    result = OUT / "drive/RESULT.json"
    helper.publish(base, "readout", OUT, [*source, proof, log, *([result] if result.is_file() else [])])
    assert result.is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
