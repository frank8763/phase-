"""Verify the archived short records and close the bounded time-length evidence."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / "v2386_shifted_time_length_screen"
PRIOR = RUNS / "v2385_shifted_certificates_attribution"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    end = time.monotonic()+1800
    while not (PRIOR / "QUEUE_EXIT").is_file():
        live = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2385-shifted-attribution.service"])
        assert live.returncode == 0 and time.monotonic() < end
        time.sleep(10)
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "0"
    spec = importlib.util.spec_from_file_location("phase_v2386_service", ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    host = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(host)
    host.OUT, host.HERE, host.WAVE = OUT, HERE, "phase-v2386-shifted-time-length"
    base = host.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    inputs, receipts = {}, []
    for case in ("minus30", "plus30"):
        receipt = host.receipt(f"phase-v2382-shifted-crossing-pair-{case}-short")
        proof = base.read(receipt)
        release = base.transport_api(f"{record.API}/releases/{proof['release_id']}")
        asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
        raw = record.get_bytes(asset, token)
        assert record.transport.sha(raw) == proof["index_sha256"]
        index = json.loads(raw)
        assert index["sha256"] == proof["archive_sha256"]
        prefix = f"runs/v2382_shifted_crossing_pairs/{case}/visible_crossing_B/SHORT/drive/"
        for row in index["members"]:
            name = row["name"]
            if name.startswith(prefix):
                data = (ROOT / name).read_bytes()
                assert len(data) == row["bytes"] and record.transport.sha(data) == row["sha256"]
                inputs[name] = row["sha256"]
        receipts.append(receipt)
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    binding = OUT / "INPUTS.json"
    record.save(binding, record.transport.encoded(inputs))
    proof = OUT / "SOURCE_READBACK.json"
    source = [HERE / item for item in ("PROTOCOL.md", "screen.py", "dispatch.py")]
    source += [binding, *receipts, host.receipt("phase-v2385-shifted-attribution-readout"),
               ROOT / "experiments/v2385_shifted_certificates_attribution/screen.py",
               ROOT / "experiments/v2382_shifted_crossing_pairs/run.py"]
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(source, "Freeze the shifted complete-stop timing and length grid")
        record.save(proof, record.transport.encoded(record.readback(source)))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    unit = "phase-v2386-shifted-certificate-grid"
    try:
        env = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", unit, "300s", *env], check=True)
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
    host.publish(base, "grid", OUT, [*source, proof, log, *([result] if result.is_file() else [])])
    assert result.is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
