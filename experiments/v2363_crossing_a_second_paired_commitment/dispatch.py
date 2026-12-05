"""Own the paired experiment on the next fixed A start."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2363_crossing_a_second_paired_commitment"
REFERENCE = ROOT / "runs/v2362_crossing_a_second_visible_reference"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_reference():
    receipt = ROOT / "runs/phase-v2362-crossing-a-second-visible-reference-20261206-transport/REMOTE_CLOSURE.json"
    for _ in range(90):
        if receipt.is_file():
            return receipt
        running = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2362-second-visible-reference.service"])
        if running.returncode:
            break
        time.sleep(10)
    raise RuntimeError("The next reference did not produce a verified remote receipt")


def run_service(base, phase, wall):
    unit = f"phase-v2363-second-a-{phase.lower()}"
    env = [*base.service_environment()[:-1], str(HERE / "run.py"), phase]
    subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", unit, f"{wall}s", *env], check=True)
    ctl = ["systemctl", "--user"]
    pid = subprocess.check_output(ctl+["show", unit, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with (OUT / "OWNED_CHILD").open("a") as file:
            file.write(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run(ctl+["is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    log = OUT / f"{phase}.console"
    with log.open("x") as file:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=file, check=True)
    return log


def publish(base, path, arm, extras):
    record = base.record
    records = [path / "drive" / name for name in (*base.NAMES, "TRAJECTORY_AUDIT.json", "LONG_ATTEMPTS.jsonl", "LONG_CERTIFICATE.json")
               if (path / "drive" / name).is_file()]
    tag = f"phase-v2363-second-a-pair-{arm.lower()}-20261206"

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Second pre-registered A start matched commitment experiment and complete audit."
        return base.transport_api(route, value=value)

    with base.locks():
        record.transport.api = scoped
        record.sync([*records, *extras], f"Record the second A matched commitment arm {arm}")
        record.archive(path, tag, extra=[*records, *extras])
        record.transport.api = base.transport_api


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    reference_receipt = wait_reference()
    deadline = time.monotonic()+2400
    base = load("phase_v2363_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    common = load("phase_v2363_classify", ROOT / "experiments/v2357_crossing_a_paired_commitment/dispatch.py")
    record = base.record
    parent = base.read(reference_receipt)
    assert parent["verified_members"] > 0
    for name, digest in parent["git_readback"]["files"].items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    old_pair_receipt = ROOT / "runs/phase-v2357-crossing-a-pair-long-20261206-transport/REMOTE_CLOSURE.json"
    paired_source = [ROOT / "experiments/v2357_crossing_a_paired_commitment" / name for name in ("run.py", "audit.py")]
    old_hashes = base.read(old_pair_receipt)["git_readback"]["files"]
    assert all(record.transport.sha(path.read_bytes()) == old_hashes[str(path.relative_to(ROOT))] for path in paired_source)
    assert base.read(REFERENCE / "visible_crossing_A/REFERENCE/drive/RESULT.json")["development_pose_arrival"]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    tasks = OUT / "CANDIDATE_TASKS.json"
    task = base.read(REFERENCE / "TASKS.json")["tasks"]["visible_crossing_A"]
    record.save(tasks, record.transport.encoded({"tasks": {"visible_crossing_B": task}}))
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")] + [
        reference_receipt, old_pair_receipt, tasks, *paired_source]
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {arm: "unexecuted" for arm in common.ARMS}
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the matched second pre-screened A start")
        record.save(proof, record.transport.encoded(record.readback(source)))
        gate.rename(saved)
    try:
        console = run_service(base, "preflight", 90)
        preflight = OUT / "PREFLIGHT.json"
        extras = [*source, proof, console]
        if preflight.is_file():
            extras.append(preflight)
        if not preflight.is_file() or not base.read(preflight)["passed"]:
            scope = OUT / "FIRST_FRAME"
            (scope / "drive").mkdir(parents=True, exist_ok=False)
            record.save(scope / "drive/RESULT.json", record.transport.encoded({"both_unexecuted": True,
                "preflight_report_present": preflight.is_file(), "new_physical_steps": 0}))
            publish(base, scope, "entry", extras)
            return
        shared = OUT / "PAIR_READBACK.json"
        with base.locks():
            record.sync([preflight], "Bind the second A common first-frame and parking qualification")
            record.save(shared, record.transport.encoded(record.readback([preflight, *source])))
        for arm in common.ARMS:
            if time.monotonic()+840 >= deadline:
                break
            console = run_service(base, arm, 720)
            scope = OUT / "visible_crossing_A" / arm
            folder = scope / "drive"
            folder.mkdir(parents=True, exist_ok=True)
            if not any((folder / name).exists() for name in ("RESULT.json", "FAILURE.json")):
                record.save(folder / "FAILURE.json", record.transport.encoded({"stage": "NO_TERMINAL_RECORD"}))
            publish(base, scope, arm, [*extras, shared, console])
            states[arm] = common.classify(base, scope)
            if states[arm] == "technical_censor":
                break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
