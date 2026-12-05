"""Keep the two static courses serial, audited, and remotely recoverable."""
from datetime import datetime, timedelta
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2330_static_terminal_alignment"
PARENT = ROOT / "runs/v2328_global_static_entry_clearance"
TASKS = ("west_east_aligned", "east_west_aligned")
METHODS = ("REFERENCE", "RP-CCR-GUIDED", "RPP", "DWA", "MPPI")
DEADLINE = datetime.fromisoformat("2026-12-06T01:45:00+08:00")
spec = importlib.util.spec_from_file_location("phase_static_archive",
    ROOT / "experiments/v2323_global_static_pair/dispatch.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
record = base.record


def read(path):
    return json.loads(path.read_text())


def service(task, method, stage, wall):
    scope = OUT if stage == "preflight" else OUT / task / method
    name = f"phase-v2330-{task.replace('_', '-')}-{method.lower()}-{stage}"
    launch = ROOT / "experiments/phase_cpu_partition/launch.sh"
    env = [*base.service_environment()[:-1], str(HERE / "run_aligned.py")]
    subprocess.run([str(launch), "2", name, f"{wall}s", *env, stage, task, method], check=True)
    systemctl = ["systemctl", "--user"]
    pid = subprocess.check_output(systemctl + ["show", name, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        start = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with (OUT / "OWNED_CHILD").open("a") as stream:
            stream.write(f"{name} {pid} {start} {boot}\n")
    while subprocess.run(systemctl + ["is-active", "--quiet", name]).returncode == 0:
        time.sleep(2)
    scope.mkdir(parents=True, exist_ok=True)
    with (scope / (stage+".console")).open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", name, "--no-pager", "-o", "cat"],
                       stdout=stream, check=True)


def freeze():
    inherited = read(PARENT / "SOURCE_READBACK.json")
    for name, expected in inherited["files"].items():
        assert record.transport.sha((ROOT / name).read_bytes()) == expected, name
    paths = [HERE / name for name in ("PROTOCOL.md", "prepare.py", "run_aligned.py",
                                     "paired_drive.py", "dispatch_aligned.py")]
    paths += [OUT / name for name in ("TASKS.json", "BUILD.json", "PREFLIGHT.json")]
    paths += [ROOT / "docs/PHASE_20261205_OVERNIGHT.md"]
    with base.locks():
        record.sync(paths, "Freeze two whole-course static terminal-alignment tests")
        proof = record.readback(paths)
        proof["inherited_verified_commit"] = inherited["commit"]
        proof["files"] = {**inherited["files"], **proof["files"]}
        record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close(task, method):
    scope = OUT / task / method
    drive = scope / "drive"
    drive.mkdir(parents=True, exist_ok=True)
    if not any((drive / name).is_file() for name in base.NAMES[:2]):
        record.save(drive / "FAILURE.json", record.transport.encoded({
            "stage": "SERVICE_EXIT_WITHOUT_TERMINAL_RECORD", "formal_task": False,
        }))
    names = (*base.NAMES, "COMMON_GUARD_AUDIT.json", "CURVATURE_BANK_AUDIT.json")
    evidence = [drive / name for name in names if (drive / name).is_file()]
    pair = OUT / task / "PAIR_READBACK.json"
    extras = [HERE / "PROTOCOL.md", OUT / "TASKS.json", OUT / "SOURCE_READBACK.json"]
    if method != "REFERENCE":
        extras.append(pair)
    tag = f"phase-v2330-{task.replace('_', '-')}-{method.lower()}-20261206"

    def scoped_api(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = f"V2330 static full-course terminal-alignment comparison, {task} and {method}."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync(evidence + extras, f"Record static terminal alignment {task} {method}")
        record.transport.api = scoped_api
        try:
            record.archive(scope, tag, extra=evidence+extras)
        finally:
            record.transport.api = base.transport_api
    with (OUT / "CLOSED_ASSIGNMENTS").open("a") as stream:
        stream.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {task} {method}\n")
    if (drive / "FAILURE.json").is_file():
        raise RuntimeError(f"Physical or recorder anomaly for {task} {method}")
    if method != "REFERENCE":
        assert read(drive / "CURVATURE_BANK_AUDIT.json")["passed"]
        return
    if not read(drive / "RESULT.json")["development_pose_arrival"]:
        return
    assert all(read(drive / name)["passed"] for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRACE_AUDIT.json"))
    remote = read(ROOT / "runs" / (tag+"-transport") / "REMOTE_CLOSURE.json")
    input_paths = evidence + [drive / "vehicle" / name for name in (
        "SETUP.json", "INITIAL_STATE.npz", "scene_model.mjb", "SENSORS.json.gz")]
    record.save(pair, record.transport.encoded({
        "remote_reference_release_id": remote["release_id"],
        "remote_reference_archive_sha256": remote["archive_sha256"],
        "local_inputs": {str(p.relative_to(ROOT)): record.transport.sha(p.read_bytes()) for p in input_paths},
    }))


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    gate = ROOT / "REVIEW_PENDING"
    assert gate.read_text().startswith("V2329 static recovery closed.")
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now().astimezone().isoformat()+"\n")
    with base.locks():
        gate.rename(OUT / "PRIOR_REVIEW_GATE")
    try:
        record.transport.api = base.transport_api
        service(TASKS[0], "REFERENCE", "preflight", 60)
        assert read(OUT / "PREFLIGHT.json")["passed"]
        freeze()
        for task in TASKS:
            for method in METHODS:
                if datetime.now().astimezone() + timedelta(minutes=18) >= DEADLINE:
                    return
                disk = int(subprocess.check_output(["du", "-s", "--block-size=1", str(OUT)], text=True).split()[0])
                if disk+384*1024**2 > 2*1024**3:
                    return
                if method != "REFERENCE" and not (OUT / task / "PAIR_READBACK.json").is_file():
                    break
                service(task, method, "drive", 660)
                terminal = OUT / task / method / "drive"
                if method != "REFERENCE" and (terminal / "RESULT.json").is_file():
                    service(task, method, "audit", 120)
                close(task, method)
    finally:
        with gate.open("x") as stream:
            stream.write("V2330 overnight static queue closed. Check its dynamic entry conditions.\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
