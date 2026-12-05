"""Bind actual A reference bytes and run one observation-first study."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2414_a_observation_first_dense"
WAIT = RUNS / "v2413_static_reserve_readout"
WAVE = "phase-v2414-a-observation-first"
SOURCES = (
    ("v2356_crossing_a_visible_reference", "phase-v2356-crossing-a-visible-reference",
     "v2357_crossing_a_paired_commitment", "phase-v2357-crossing-a-pair-short"),
    ("v2362_crossing_a_second_visible_reference", "phase-v2362-crossing-a-second-visible-reference",
     "v2363_crossing_a_second_paired_commitment", "phase-v2363-second-a-pair-short"),
)


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def wait_parent():
    deadline = time.monotonic()+10000
    while not (WAIT / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2413-static-reserve-readout"]).returncode == 0
        time.sleep(10)
    owners = RUNS / "v2411_static_tracking_reserve_trial/OWNED_CHILD"
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for line in owners.read_text().splitlines():
        unit, pid, ticks, previous = line.split()
        f = Path("/proc") / pid / "stat"
        if f.is_file():
            assert previous != boot or f.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit


def bind(base, helper, transport):
    anchors, hashes = [], {}
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for ref, tag, candidate, pair_tag in SOURCES:
        closure = helper.receipt(tag)
        proof = base.read(closure)
        assert proof["verified_blocks"] and proof["verified_members"]
        release = base.transport_api(f"{record.API}/releases/{proof['release_id']}")
        asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
        raw = record.get_bytes(asset, token)
        assert record.transport.sha(raw) == proof["index_sha256"]
        index = json.loads(raw)
        assert index["sha256"] == proof["archive_sha256"]
        members = {row["name"]: row["sha256"] for row in index["members"]}
        root = RUNS / ref
        drive = root / "visible_crossing_A/REFERENCE/drive"
        paths = [root / "TASKS.json", *[drive / name for name in (
            "RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "ACTOR_AUDIT.json")]]
        paths += [drive / "vehicle" / name for name in (
            "SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz")]
        for path in paths:
            name = str(path.relative_to(ROOT))
            assert transport.digest(record, path) == members[name], name
            hashes[name] = members[name]
        pair = helper.receipt(pair_tag)
        gate = RUNS / candidate / "PREFLIGHT.json"
        transport.bound_git(base, gate, pair)
        anchors += [closure, pair, gate]
    return anchors, hashes


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_parent()
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    transport = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transport.OUT, transport.HERE, transport.WAVE = OUT, HERE, WAVE
    transport.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    anchors, hashes = bind(base, helper, transport)
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    source = [*anchors, *[HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")]]
    source += [EXP / name for name in (
        "v2390_dense_causal_prospective/run.py", "v2382_shifted_crossing_pairs/run.py",
        "v2357_crossing_a_paired_commitment/run.py", "v2361_crossing_periodic_constraint_tube/tube.py",
        "v2385_shifted_certificates_attribution/screen.py", "v2346_crossing_certified_refuge_branch/run.py",
    )]
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(source, "Freeze an observation-first A diagnostic on both archived physical references")
        latest = record.readback(source)
        hashes.update(latest["files"])
        record.save(proof, record.transport.encoded({"commit": latest["commit"], "files": hashes}))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    unit = WAVE+"-compute"
    try:
        command = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "2", unit, "600s", *command], check=True)
        ctl = ["systemctl", "--user"]
        pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
        stat = Path("/proc") / pid / "stat"
        if pid.isdecimal() and stat.is_file():
            ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            (OUT / "OWNED_CHILD").write_text(f"{unit} {pid} {ticks} {boot}\n")
        while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
            time.sleep(2)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    log = OUT / "compute.console"
    with log.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "-o", "cat", "--no-pager"], stdout=stream, check=True)
    files = [*source, proof, log, OUT / "QUEUE.once"]
    if (OUT / "OWNED_CHILD").is_file():
        files.append(OUT / "OWNED_CHILD")
    helper.publish(base, "readout", OUT, files)
    assert (OUT / "drive/RESULT.json").is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
