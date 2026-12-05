"""Recover causal evidence from the already archived physical B pair."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2372_b_allocator_exact_audit"
UNIT = "phase-v2372-b-exact-audit"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def checked_inputs(base):
    record = base.record
    bound = {}
    source = []
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for arm in ("short", "long"):
        receipt = ROOT / "runs" / f"phase-v2368-b-pair-{arm}-20261206-transport/REMOTE_CLOSURE.json"
        proof = base.read(receipt)
        release = base.transport_api(f"{record.API}/releases/{proof['release_id']}")
        asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
        raw = record.get_bytes(asset, token)
        assert record.transport.sha(raw) == proof["index_sha256"]
        index = json.loads(raw)
        assert index["sha256"] == proof["archive_sha256"]
        prefix = f"runs/v2368_b_prospective_pair/visible_crossing_B/{arm.upper()}/drive/"
        for entry in index["members"]:
            name = entry["name"]
            if name.startswith(prefix):
                path = ROOT / name
                assert len(data := path.read_bytes()) == entry["bytes"]
                assert record.transport.sha(data) == entry["sha256"], name
                bound[name] = entry["sha256"]
        source.append(receipt)
    proof = OUT / "ACTUAL_INPUTS.json"
    record.save(proof, record.transport.encoded(bound))
    return [*source, proof]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    base = load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = checked_inputs(base) + [HERE / name for name in ("PROTOCOL.md", "audit.py", "dispatch.py")]
    source += [ROOT / "experiments/v855_renewal_worker/actuator_commands.py",
               ROOT / "runs/v2368_b_prospective_pair/CANDIDATE_TASKS.json"]
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.sync(source, "Freeze the exact native allocator reconstruction for the archived B pair")
        record.save(proof, record.transport.encoded(record.readback(source)))
        gate.rename(saved)
    try:
        env = [*base.service_environment()[:-1], str(HERE / "audit.py")]
        subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", UNIT, "180s", *env], check=True)
        ctl = ["systemctl", "--user"]
        pid = subprocess.check_output(ctl+["show", UNIT, "-p", "MainPID", "--value"], text=True).strip()
        stat = Path(f"/proc/{pid}/stat")
        if pid.isdecimal() and stat.is_file():
            ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            (OUT / "OWNED_CHILD").write_text(f"{UNIT} {pid} {ticks} {boot}\n")
        while subprocess.run(ctl+["is-active", "--quiet", UNIT]).returncode == 0:
            time.sleep(2)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    console = OUT / "SERVICE.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", UNIT, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    scope = OUT / "EVIDENCE"
    terminal = scope / "drive/RESULT.json"
    terminal.parent.mkdir(parents=True)
    observed = OUT / "drive/RESULT.json"
    if observed.is_file():
        record.save(terminal, observed.read_bytes())
    else:
        terminal = scope / "drive/FAILURE.json"
        record.save(terminal, record.transport.encoded({"stage": "RECOVERED_CAUSAL_AUDIT", "active_or_retried_physics": False}))
    extra = [*source, proof, console, terminal]
    if observed.is_file():
        extra.append(observed)
    with base.locks():
        record.sync(extra, "Record the supplemental exact-actuator audit of the existing B pair")
        record.archive(scope, "phase-v2372-b-exact-allocator-audit-20261206", extra=extra)
    assert observed.is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
