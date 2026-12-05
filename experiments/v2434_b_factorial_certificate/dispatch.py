"""Bind archived B inputs, run the once-only certificate screen and publish."""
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
EXP = ROOT / "experiments"
OUT = RUNS / "v2434_b_factorial_certificate"
PARENT = RUNS / "v2407_joint_crossing_pairs"
PARENT_WAVE = "phase-v2407-joint-crossing-pairs"
WAVE = "phase-v2434-b-factorial-certificate"
CASES = ("minus30", "plus30")
KEY = "visible_crossing_B"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def indexed_members(base, receipt, token):
    proof = base.read(receipt)
    assert proof["verified_members"] and proof["verified_blocks"]
    record = base.record
    release = base.transport_api(f"{record.API}/releases/{proof['release_id']}")
    asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
    data = record.get_bytes(asset, token)
    assert record.transport.sha(data) == proof["index_sha256"]
    index = json.loads(data)
    assert index["sha256"] == proof["archive_sha256"]
    return {row["name"]: row["sha256"] for row in index["members"]}


def bind(base, helper, binding):
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    files, anchors = {}, []
    for case in CASES:
        scope = PARENT / case
        pair = scope / "PAIR/drive/RESULT.json"
        receipt = helper.receipt(f"{PARENT_WAVE}-{case}-pair")
        binding.bound_git(base, pair, receipt)
        assert base.read(pair)["passed"]
        anchors.extend((pair, receipt))
        for arm in ("long", "dense"):
            receipt = helper.receipt(f"{PARENT_WAVE}-{case}-{arm}")
            drive = scope / KEY / arm.upper() / "drive"
            attempts = drive / "LONG_ATTEMPTS.jsonl"
            paths = [attempts, scope / "CANDIDATE_TASKS.json"]
            if arm == "long":
                paths.extend(drive / "vehicle" / name for name in (
                    "SETUP.json", "SENSORS.json.gz", "BODY_COMMANDS.json", "NATIVE_TRACE.npz"))
            for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"):
                audit = drive / f"{name}.json"
                binding.bound_git(base, audit, receipt)
                assert base.read(audit)["passed"]
            binding.bound_git(base, attempts, receipt)
            indexed = indexed_members(base, receipt, token)
            for path in paths:
                relative = str(path.relative_to(ROOT))
                digest = indexed[relative]
                assert binding.digest(record, path) == digest, relative
                assert files.setdefault(relative, digest) == digest
            admission = scope / "ADMISSION_READBACK.json"
            binding.bound_git(base, admission, receipt)
            for relative, digest in base.read(admission)["files"].items():
                assert binding.digest(record, ROOT / relative) == digest, relative
                assert files.setdefault(relative, digest) == digest
            anchors.extend((receipt, attempts, admission))
    return files, anchors


def compute(base):
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    unit = WAVE + "-compute"
    ctl = ["systemctl", "--user"]
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        command = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "2", unit, "300s", *command], check=True)
        pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
        stat = Path("/proc") / pid / "stat"
        ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        (OUT / "OWNED_CHILD").write_text(f"{unit} {pid} {ticks} {boot}\n")
        while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
            time.sleep(2)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    console = OUT / "compute.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user-unit=" + unit, "-o", "cat", "--no-pager"], stdout=stream, check=True)
    return console


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    files, anchors = bind(base, helper, binding)
    source = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")]
    source.extend(EXP / name for name in (
        "v2414_a_observation_first_dense/screen.py", "v2385_shifted_certificates_attribution/screen.py"))
    source = [*source, *anchors]
    proof = OUT / "SOURCE_READBACK.json"
    once = OUT / "QUEUE.once"
    with base.locks():
        with once.open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat()+"\n")
        record.sync(source, "Freeze B factorial certificate screening on both common measured prefixes")
        anchored = record.readback(source)
        for relative, digest in anchored["files"].items():
            assert files.setdefault(relative, digest) == digest, relative
        record.save(proof, record.transport.encoded({"commit": anchored["commit"], "files": files}))
    console = compute(base)
    result = OUT / "drive/RESULT.json"
    terminal = OUT / "COMPUTE_EXIT"
    terminal.write_text("0\n" if result.is_file() else "1\n")
    helper.publish(base, "readout", OUT, [*source, proof, once, console, terminal, OUT / "OWNED_CHILD"])
    assert result.is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
