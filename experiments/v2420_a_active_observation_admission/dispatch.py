"""Bind the corrected viewpoints and own one initial certificate calculation."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2420_a_active_observation_admission"
VIEW = RUNS / "v2419_a_viewpoint_binding"
WAVE = "phase-v2420-a-active-observation-admission"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert (VIEW / "PUBLISH_EXIT").read_text().strip() == "0"
    prior_unit = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py")
    prior_unit.verify_closed(VIEW)
    prior_unit.verify_closed(RUNS / "v2417_a_uncertainty_attribution")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    publisher = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    publisher.OUT, publisher.HERE, publisher.WAVE = OUT, HERE, WAVE
    publisher.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    view_receipt = helper.receipt("phase-v2419-a-viewpoint-binding-readout")
    views = VIEW / "drive/RESULT.json"
    publisher.bound_git(base, views, view_receipt)
    rows = base.read(views)["cases"]
    assert rows[0]["viewpoints"][1]["candidate_geometry"] and rows[1]["viewpoints"][2]["candidate_geometry"]
    archived_source = RUNS / "v2414_a_observation_first_dense/SOURCE_READBACK.json"
    prior_receipt = helper.receipt("phase-v2414-a-observation-first-readout")
    publisher.bound_git(base, archived_source, prior_receipt)
    hashes = base.read(archived_source)["files"]
    for name, expected in hashes.items():
        assert publisher.digest(record, ROOT / name) == expected, name
    source = [*[HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")],
              archived_source, prior_receipt, views, view_receipt]
    qualifier = OUT / "SOURCE_READBACK.json"
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(source, "Freeze initial start maneuver certification on actual A records")
        proof = record.readback(source)
        for name, expected in proof["files"].items():
            assert hashes.setdefault(name, expected) == expected, name
        record.save(qualifier, record.transport.encoded({"commit": proof["commit"], "files": hashes}))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    unit = WAVE+"-compute"
    try:
        command = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "2", unit, "90s", *command], check=True)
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
