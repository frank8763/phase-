"""Bind archived shifted cases, run certificate attribution and verify publication."""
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
OUT = RUNS / "v2385_shifted_certificates_attribution"
PARENT = RUNS / "v2382_shifted_crossing_pairs"
PRIOR = RUNS / "v2384_complete_overnight_readout"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    end_wait = time.monotonic()+3900
    while not (PRIOR / "QUEUE_EXIT").is_file():
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2384-overnight-publish.service"])
        assert active.returncode == 0 and time.monotonic() < end_wait
        time.sleep(10)
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "0"
    spec = importlib.util.spec_from_file_location("phase_v2385_service", ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, "phase-v2385-shifted-attribution"
    base = helper.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    states = base.read(PARENT / "ASSIGNMENTS.json")
    groups = []
    verified = {}
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for case, value in states.items():
        if not value["pair_verified"]:
            continue
        receipt = helper.receipt(f"phase-v2382-shifted-crossing-pair-{case}-long")
        readback = base.read(receipt)
        release = base.transport_api(f"{record.API}/releases/{readback['release_id']}")
        asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
        raw = record.get_bytes(asset, token)
        assert record.transport.sha(raw) == readback["index_sha256"]
        index = json.loads(raw)
        assert index["sha256"] == readback["archive_sha256"]
        prefix = str((PARENT / case / "visible_crossing_B/LONG/drive").relative_to(ROOT)) + "/"
        for row in index["members"]:
            name = row["name"]
            if name.startswith(prefix):
                data = (ROOT / name).read_bytes()
                assert len(data) == row["bytes"] and record.transport.sha(data) == row["sha256"]
                verified[name] = row["sha256"]
        groups.append(receipt)
    assert groups
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    anchors = OUT / "INPUTS.json"
    record.save(anchors, record.transport.encoded(verified))
    source = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")]
    source += [ROOT / "experiments/v2382_shifted_crossing_pairs/run.py", anchors, *groups]
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(source, "Freeze the logged shifted crossing certificate attribution")
        record.save(proof, record.transport.encoded(record.readback(source)))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        name = "phase-v2385-certificate-screen"
        env = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", name, "180s", *env], check=True)
        ctl = ["systemctl", "--user"]
        pid = subprocess.check_output(ctl+["show", name, "-p", "MainPID", "--value"], text=True).strip()
        stat = Path(f"/proc/{pid}/stat")
        if pid.isdecimal() and stat.is_file():
            ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            (OUT / "OWNED_CHILD").write_text(f"{name} {pid} {ticks} {boot}\n")
        while subprocess.run(ctl+["is-active", "--quiet", name]).returncode == 0:
            time.sleep(2)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    log = OUT / "SERVICE.console"
    with log.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", name, "--no-pager", "-o", "cat"], stdout=stream, check=True)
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
