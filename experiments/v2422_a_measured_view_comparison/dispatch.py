"""Bind the full archived paired inputs and compute measured viewpoint effects."""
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
OUT = RUNS / "v2422_a_measured_view_comparison"
ACTIVE = RUNS / "v2421_a_active_view_capture"
WAVE = "phase-v2422-a-measured-view-comparison"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closure = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py")
    closure.verify_closed(ACTIVE)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    publisher = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    publisher.OUT, publisher.HERE, publisher.WAVE = OUT, HERE, WAVE
    publisher.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    capture = helper.receipt("phase-v2421-a-active-view-capture-capture")
    closed = base.read(capture)
    assert closed["verified_members"] and closed["verified_blocks"]
    drive = ACTIVE / "visible_crossing_A/PEEK/drive"
    archived = RUNS / "v2414_a_observation_first_dense"
    original_result = archived / "drive/RESULT.json"
    original_source = archived / "SOURCE_READBACK.json"
    old_receipt = helper.receipt("phase-v2414-a-observation-first-readout")
    for path in (original_result, original_source):
        publisher.bound_git(base, path, old_receipt)
    hashes = dict(base.read(original_source)["files"])
    release = base.transport_api(f"{record.API}/releases/{closed['release_id']}")
    asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    raw = record.get_bytes(asset, token)
    assert record.transport.sha(raw) == closed["index_sha256"]
    indexed = json.loads(raw)
    assert indexed["sha256"] == closed["archive_sha256"]
    expected = {row["name"]: row["sha256"] for row in indexed["members"]}
    paths = [ACTIVE / name for name in ("PREFLIGHT.json", "CANDIDATE_TASKS.json")]
    paths += [drive / name for name in ("RESULT.json","REPLAY.json","INDEPENDENT_AUDIT.json",
                                        "TRAJECTORY_AUDIT.json","ACTIVE_OBSERVATION.jsonl")]
    paths += [drive / "vehicle" / name for name in ("SETUP.json","NATIVE_TRACE.npz",
                "BODY_COMMANDS.json","SENSORS.json.gz")]
    for path in paths:
        key = str(path.relative_to(ROOT))
        assert publisher.digest(record,path) == expected[key], key
        hashes[key] = expected[key]
    assert all(base.read(drive / name)["passed"] for name in (
        "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"))
    source = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")]
    source += [capture, old_receipt, original_result, original_source, drive / "RESULT.json"]
    qualifier = OUT / "SOURCE_READBACK.json"
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(source, "Freeze the measured A active and stationary viewpoint comparison")
        proof = record.readback(source)
        for name, expected in proof["files"].items():
            assert hashes.setdefault(name, expected) == expected, name
        record.save(qualifier, record.transport.encoded({"commit": proof["commit"], "files": hashes}))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    unit = WAVE+"-compute"
    try:
        command = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "2", unit, "360s", *command], check=True)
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
        subprocess.run(["journalctl", "--user", "-u", unit, "-o", "cat", "--no-pager"],
                       stdout=stream, check=True)
    extra = [*source, qualifier, log, OUT / "QUEUE.once"]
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
