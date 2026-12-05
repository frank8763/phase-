"""Bind both fully verified late-acquisition measurements and compare them."""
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
OUT = RUNS / "v2427_a_late_measurement_comparison"
PARENT = RUNS / "v2426_a_late_paired_observation"
WAVE = "phase-v2427-a-late-measurement-comparison"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def bind(base,helper,publisher):
    record=base.record
    hashes, anchors = {}, []
    token=record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    for arm in ("stationary","active"):
        closure=helper.receipt(f"phase-v2426-a-late-paired-{arm}")
        proof=base.read(closure)
        assert proof["verified_blocks"] and proof["verified_members"]
        scope=PARENT/arm
        source=scope/"SOURCE_READBACK.json"
        publisher.bound_git(base,source,closure)
        for name,digest in base.read(source)["files"].items():
            assert publisher.digest(record,ROOT/name)==digest,name
            assert hashes.setdefault(name,digest)==digest
        archive=base.transport_api(f"{record.API}/releases/{proof['release_id']}")
        asset,=[row for row in archive["assets"] if row["name"]=="ROUND.INDEX.json"]
        raw=record.get_bytes(asset,token)
        assert record.transport.sha(raw)==proof["index_sha256"]
        index=json.loads(raw)
        assert index["sha256"]==proof["archive_sha256"]
        entries={entry["name"]:entry["sha256"] for entry in index["members"]}
        drive=scope/"visible_crossing_A/PEEK/drive"
        files=[drive/name for name in ("RESULT.json","PREFIX_AUDIT.json","TRAJECTORY_AUDIT.json")]
        files += [drive/"vehicle"/name for name in ("BODY_COMMANDS.json","SENSORS.json.gz","SETUP.json","NATIVE_TRACE.npz")]
        for path in files:
            name=str(path.relative_to(ROOT))
            assert publisher.digest(record,path)==entries[name],name
            assert hashes.setdefault(name,entries[name])==entries[name]
        assert base.read(drive/"TRAJECTORY_AUDIT.json")["passed"]
        anchors += [closure,source]
    return hashes,anchors


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    end=time.monotonic()+2700
    while not (PARENT/"QUEUE_EXIT").is_file():
        assert time.monotonic()<end
        assert subprocess.run(["systemctl","--user","is-active","--quiet","phase-v2426-a-late-paired"]).returncode==0
        time.sleep(10)
    close=load(EXP/"v2417_a_uncertainty_attribution/dispatch.py")
    close.verify_closed(PARENT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    publisher = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    publisher.OUT, publisher.HERE, publisher.WAVE = OUT, HERE, WAVE
    publisher.configure(base, helper)
    record=base.record
    record.transport.api=base.transport_api
    summary=helper.receipt("phase-v2426-a-late-paired-summary")
    state=PARENT/"ASSIGNMENTS.json"
    publisher.bound_git(base,state,summary)
    assert all(a["classification"]=="completed_observation" for a in base.read(state).values())
    hashes, receipts=bind(base,helper,publisher)
    source=[HERE/name for name in ("PROTOCOL.md","screen.py","dispatch.py")]
    source += [summary,state,*receipts,EXP/"v2414_a_observation_first_dense/screen.py"]
    qualifier = OUT / "SOURCE_READBACK.json"
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(source, "Freeze the fully measured later A sensing comparison")
        proof = record.readback(source)
        for name, expected in proof["files"].items():
            assert hashes.setdefault(name, expected) == expected, name
        record.save(qualifier, record.transport.encoded({"commit": proof["commit"], "files": hashes}))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    unit = WAVE+"-compute"
    try:
        command = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "2", unit, "480s", *command], check=True)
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
