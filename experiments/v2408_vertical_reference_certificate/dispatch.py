"""Verify the existing reference records and own one full certificate diagnosis."""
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
OUT = RUNS / "v2408_vertical_reference_certificate"
ACTIVE = RUNS / "v2407_joint_crossing_pairs"
ALIGNED = RUNS / "v2397_vertical_source_continuation"
EXPANDED = RUNS / "v2400_vertical_common_grid"
PARENT = "phase-v2407-joint-crossing-pairs"
WAVE = "phase-v2408-vertical-reference-certificate"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait():
    deadline = time.monotonic()+16500
    while not (ACTIVE / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT]).returncode == 0
        time.sleep(10)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    owners = ACTIVE / "OWNED_CHILD"
    if owners.is_file():
        for line in owners.read_text().splitlines():
            unit, pid, ticks, previous_boot = line.split()
            path = Path("/proc") / pid / "stat"
            if path.exists():
                assert previous_boot != boot or path.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit


def reference_inputs(base, helper, transport):
    record = base.record
    frozen = EXPANDED / "SOURCE_READBACK.json"
    source_receipt = helper.receipt("phase-v2400-vertical-common-grid-source")
    transport.bound_git(base, frozen, source_receipt)
    hashes = dict(base.read(frozen)["files"])
    source = [frozen, source_receipt]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for direction, folder, tag in (
        ("north_south_full_pose", RUNS / "v2396_vertical_static_dispatch",
         "phase-v2396-vertical-static-north-south-full-pose-reference"),
        ("south_north_full_pose", ALIGNED, "phase-v2397-vertical-continuation-south-north-full-pose-reference"),
    ):
        receipt = helper.receipt(tag)
        proof = base.read(receipt)
        assert proof["verified_blocks"] and proof["verified_members"]
        release = base.transport_api(f"{record.API}/releases/{proof['release_id']}")
        asset, = [row for row in release["assets"] if row["name"] == "ROUND.INDEX.json"]
        index = record.get_bytes(asset, token)
        assert record.transport.sha(index) == proof["index_sha256"]
        content = json.loads(index)
        assert content["sha256"] == proof["archive_sha256"]
        members = {row["name"]: row["sha256"] for row in content["members"]}
        drive = folder / direction / "REFERENCE/drive"
        paths = [drive / name for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
                                         "TRACE_AUDIT.json", "DECISIONS.jsonl")]
        paths += [drive / "vehicle" / name for name in ("SETUP.json", "BODY_COMMANDS.json",
                                                      "NATIVE_TRACE.npz", "INITIAL_STATE.npz")]
        for path in paths:
            relative = str(path.relative_to(ROOT))
            assert hashes.setdefault(relative, members[relative]) == members[relative], relative
        source.append(receipt)
    for name, expected in hashes.items():
        assert transport.digest(record, ROOT / name) == expected, name
    return source, hashes


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait()
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    transport = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transport.OUT, transport.HERE, transport.WAVE = OUT, HERE, WAVE
    transport.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    anchors, hashes = reference_inputs(base, helper, transport)
    files = [*anchors, *[HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")],
             EXP / "v2385_shifted_certificates_attribution/screen.py",
             EXP / "v855_renewal_worker/actuator_commands.py"]
    freeze = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(files, "Freeze the complete vertical reference certificate diagnosis")
        proof = record.readback(files)
        for name, sha in proof["files"].items():
            assert hashes.setdefault(name, sha) == sha, name
        record.save(freeze, record.transport.encoded({"commit": proof["commit"], "files": hashes}))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    unit = WAVE+"-compute"
    try:
        command = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "2", unit, "360s", *command], check=True)
        ctl = ["systemctl", "--user"]
        pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
        path = Path("/proc") / pid / "stat"
        if pid.isdecimal() and path.is_file():
            ticks = path.read_text().rsplit(")", 1)[1].split()[19]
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
        subprocess.run(["journalctl", "--user", "-u", unit, "-o", "cat", "--no-pager"], stdout=stream, check=True)
    extra = [*files, freeze, console, OUT / "QUEUE.once"]
    if (OUT / "OWNED_CHILD").is_file():
        extra.append(OUT / "OWNED_CHILD")
    helper.publish(base, "readout", OUT, extra)
    assert (OUT / "drive/RESULT.json").is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
