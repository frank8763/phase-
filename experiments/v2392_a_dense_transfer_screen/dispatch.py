"""Verify both independent A traces and close the transfer screen after B validation."""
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
OUT = RUNS / "v2392_a_dense_transfer_screen"
PRIOR = RUNS / "v2391_dense_causal_readout"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    until = time.monotonic()+2700
    while not (PRIOR / "QUEUE_EXIT").is_file():
        running = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2391-dense-readout.service"])
        assert running.returncode == 0 and time.monotonic() < until
        time.sleep(10)
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "0"
    spec = importlib.util.spec_from_file_location("phase_v2392_launcher", ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.WAVE = "phase-v2392-a-dense-transfer"
    base = helper.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    outcome = base.read(PRIOR / "drive/RESULT.json")
    assert outcome["verified_dense_comparisons"]
    roots = {"v2357-crossing-a-pair-short": "v2357_crossing_a_paired_commitment",
             "v2363-second-a-pair-short": "v2363_crossing_a_second_paired_commitment"}
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    verified = {}
    receipts = []
    for tag, root in roots.items():
        receipt = helper.receipt(f"phase-{tag}")
        proof = base.read(receipt)
        release = base.transport_api(f"{record.API}/releases/{proof['release_id']}")
        asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
        encoded = record.get_bytes(asset, token)
        assert record.transport.sha(encoded) == proof["index_sha256"]
        archive = json.loads(encoded)
        assert archive["sha256"] == proof["archive_sha256"]
        prefix = f"runs/{root}/visible_crossing_A/SHORT/drive/"
        for row in archive["members"]:
            name = row["name"]
            if name.startswith(prefix):
                raw = (ROOT / name).read_bytes()
                assert len(raw) == row["bytes"] and record.transport.sha(raw) == row["sha256"], name
                verified[name] = row["sha256"]
        receipts.append(receipt)
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    binding = OUT / "INPUTS.json"
    record.save(binding, record.transport.encoded(verified))
    proof = OUT / "SOURCE_READBACK.json"
    source = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")]
    source += [binding, *receipts, helper.receipt("phase-v2391-dense-causal-evidence"),
               ROOT / "experiments/v2390_dense_causal_prospective/run.py"]
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(source, "Freeze the unchanged dense causal policy transfer to both retained A conditions")
        record.save(proof, record.transport.encoded(record.readback(source)))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    unit = "phase-v2392-a-dense-screen"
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
    console = OUT / "SERVICE.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    result = OUT / "drive/RESULT.json"
    helper.publish(base, "readout", OUT, [*source, proof, console, *([result] if result.is_file() else [])])
    assert result.is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
