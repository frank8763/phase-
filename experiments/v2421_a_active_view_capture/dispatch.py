"""Freeze and run one initial A active sensing maneuver to verified closure."""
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
OUT = RUNS / "v2421_a_active_view_capture"
QUALIFIED = RUNS / "v2420_a_active_observation_admission"
ARCHIVED = RUNS / "v2414_a_observation_first_dense"
REFERENCE = RUNS / "v2356_crossing_a_visible_reference"
WAVE = "phase-v2421-a-active-view-capture"
CASE = "visible_crossing_A"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py")
    closed.verify_closed(QUALIFIED)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    transport = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transport.OUT, transport.HERE, transport.WAVE = OUT, HERE, WAVE
    transport.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    proof = helper.receipt("phase-v2420-a-active-observation-admission-readout")
    qualified = QUALIFIED / "drive/RESULT.json"
    transport.bound_git(base, qualified, proof)
    first, second = base.read(qualified)["cases"]
    assert first["initial_peek_and_complete_stop_passed"] and first["registered_observation_native"] == 250
    assert not second["initial_peek_and_complete_stop_passed"]
    assert first["source"] == REFERENCE.name
    old_proof = helper.receipt("phase-v2414-a-observation-first-readout")
    inherited = ARCHIVED / "SOURCE_READBACK.json"
    transport.bound_git(base, inherited, old_proof)
    immutable = base.read(inherited)["files"]
    for name, sha in immutable.items():
        assert transport.digest(record, ROOT / name) == sha, name
    task = base.read(REFERENCE / "TASKS.json")["tasks"][CASE]
    assert task["dynamic"] and task["stop_native"] == 2200
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    tasks = OUT / "CANDIDATE_TASKS.json"
    record.save(tasks, record.transport.encoded({"tasks": {"visible_crossing_B": task}}))
    old_gate = RUNS / "v2357_crossing_a_paired_commitment/PREFLIGHT.json"
    preflight = OUT / "PREFLIGHT.json"
    assert base.read(old_gate)["passed"]
    record.save(preflight, old_gate.read_bytes())
    cert = OUT / "INITIAL_CERTIFICATE.json"
    record.save(cert, record.transport.encoded(first["requests"]["250"]["proof"]))
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")]
    source += [tasks, preflight, cert, qualified, proof, inherited, old_proof,
               EXP / "v2352_online_entry_trace_validation/screen.py"]
    freeze = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(source, "Freeze one qualified A active viewpoint capture")
        new = record.readback(source)
        for name, digest in new["files"].items():
            assert immutable.setdefault(name, digest) == digest, name
        record.save(freeze, record.transport.encoded({"commit": new["commit"], "files": immutable}))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    unit = WAVE+"-run"
    try:
        command = [*base.service_environment()[:-1],str(HERE/"run.py")]
        subprocess.run([str(EXP/"phase_cpu_partition/launch.sh"),"2",unit,"720s",*command],check=True)
        ctl = ["systemctl","--user"]
        pid = subprocess.check_output([*ctl,"show",unit,"-p","MainPID","--value"],text=True).strip()
        stat = Path("/proc")/pid/"stat"
        if pid.isdecimal() and stat.is_file():
            ticks = stat.read_text().rsplit(")",1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            (OUT/"OWNED_CHILD").write_text(f"{unit} {pid} {ticks} {boot}\n")
        while subprocess.run([*ctl,"is-active","--quiet",unit]).returncode == 0:
            time.sleep(2)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    console = OUT/"run.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl","--user","-u",unit,"-o","cat","--no-pager"],stdout=stream,check=True)
    scope = OUT/CASE/"PEEK"
    drive = scope/"drive"
    extras = [*source,freeze,console,OUT/"QUEUE.once"]
    for evidence in (OUT/"OWNED_CHILD",drive/"ACTIVE_OBSERVATION.jsonl",drive/"TRAJECTORY_AUDIT.json"):
        if evidence.is_file():
            extras.append(evidence)
    helper.publish(base,"capture",scope,extras)
    assert (drive/"RESULT.json").is_file() and base.read(drive/"TRAJECTORY_AUDIT.json")["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
