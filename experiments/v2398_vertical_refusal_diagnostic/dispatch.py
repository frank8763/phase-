"""Bind the archived records and run the static diagnosis when CPU2 is free."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2398_vertical_refusal_diagnostic"
CONT = ROOT / "runs/v2397_vertical_source_continuation"
PARENT = ROOT / "runs/v2396_vertical_static_dispatch"
KEY = "north_south_full_pose"
WAVE = "phase-v2398-vertical-refusal"
METHODS = ("REFERENCE", "RP-CCR-GUIDED", "RPP")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def measure_bindings(base, helper):
    record = base.record
    sha = record.transport.sha
    metadata = []
    bound = {}
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for method in METHODS:
        receipt = helper.receipt("phase-v2396-vertical-static-north-south-full-pose-"+method.lower())
        proof = base.read(receipt)
        assert proof["verified_blocks"] and proof["verified_members"]
        release = base.transport_api(f"{record.API}/releases/{proof['release_id']}")
        asset, = (row for row in release["assets"] if row["name"] == "ROUND.INDEX.json")
        index = record.get_bytes(asset, token)
        assert sha(index) == proof["index_sha256"]
        content = json.loads(index)
        assert content["sha256"] == proof["archive_sha256"]
        entries = {row["name"]: row["sha256"] for row in content["members"]}
        drive = PARENT / KEY / method / "drive"
        paths = [drive / "RESULT.json", drive / "REPLAY.json", drive / "INDEPENDENT_AUDIT.json"]
        for path in paths[1:]:
            assert base.read(path)["passed"], path
        paths += [drive / "vehicle" / name for name in (
            "SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json")]
        if method != "REFERENCE":
            paths += [drive / "COMMON_GUARD.jsonl"]
        paths += [PARENT / "TASKS.json"]
        for path in paths:
            relative = str(path.relative_to(ROOT))
            assert sha(path.read_bytes()) == entries[relative], path
            assert bound.setdefault(relative, entries[relative]) == entries[relative], path
        metadata.append(receipt)
    parent_source = PARENT / "SOURCE_READBACK.json"
    prior_hashes = base.read(parent_source)["files"]
    build = PARENT / "BUILD.json"
    binary = ROOT / base.read(build)["binary_path"]
    for path in (build, binary):
        relative = str(path.relative_to(ROOT))
        assert sha(path.read_bytes()) == prior_hashes[relative], path
        bound[relative] = prior_hashes[relative]
    geography = OUT / "GEOMETRY.json"
    bound[str(geography.relative_to(ROOT))] = sha(geography.read_bytes())
    inputs = OUT / "INPUTS.json"
    record.save(inputs, record.transport.encoded(bound))
    return [*metadata, parent_source, geography, inputs]


def wait_for_cpu2():
    stop = time.monotonic()+9000
    while not (CONT / "QUEUE_EXIT").is_file():
        alive = subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                                "phase-v2397-vertical-continuation"])
        assert time.monotonic() < stop and alive.returncode == 0
        time.sleep(10)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for line in (CONT / "OWNED_CHILD").read_text().splitlines():
        unit, pid, ticks, original_boot = line.split()
        try:
            live_ticks = (Path("/proc") / pid / "stat").read_text().rsplit(")", 1)[1].split()[19]
        except FileNotFoundError:
            continue
        assert original_boot != boot or live_ticks != ticks, unit


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    experiments = ROOT / "experiments"
    helper = load("phase_v2398_service", experiments / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(experiments / "v2323_global_static_pair/dispatch.py")
    wrapper = helper.load(experiments / "v2397_vertical_source_continuation/dispatch.py")
    wrapper.OUT, wrapper.HERE, wrapper.WAVE = OUT, HERE, WAVE
    wrapper.configure(base, helper)
    base.record.transport.api = base.transport_api
    inputs = measure_bindings(base, helper)
    wait_for_cpu2()
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        unit = WAVE + "-certificates"
        command = [*base.service_environment()[:-1], str(HERE / "screen.py"), "certificates"]
        subprocess.run([str(experiments / "phase_cpu_partition/launch.sh"), "2", unit, "240s", *command], check=True)
        ctl = ["systemctl", "--user"]
        pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
        stat = Path("/proc") / pid / "stat"
        assert pid.isdecimal() and stat.is_file()
        ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        (OUT / "OWNED_CHILD").write_text(f"{unit} {pid} {ticks} {boot}\n")
        while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
            time.sleep(2)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    console = OUT / "certificates.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "-o", "cat", "--no-pager"], stdout=stream, check=True)
    helper.publish(base, "readout", OUT, [*inputs, console, OUT / "OWNED_CHILD", OUT / "QUEUE.once",
                                          *[HERE / name for name in ("screen.py", "dispatch.py", "PROTOCOL.md")]])
    assert (OUT / "drive/RESULT.json").is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
