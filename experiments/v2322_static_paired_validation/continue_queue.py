"""Recover the existing DWA archive and continue only previously unused trials."""
from contextlib import contextmanager
from datetime import datetime, timedelta
import fcntl
import json
import os
from pathlib import Path
import subprocess
import time

import publish as pub

ROOT, OUT = pub.ROOT, pub.OUT
TASKS = ("east_passage_offset", "southwest_gentle_turn")
METHODS = ("REFERENCE", "RPP", "DWA", "MPPI", "RP-CCR")


@contextmanager
def locks():
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def retried_read(endpoint, *, value=None):
    for attempt in range(3):
        try:
            return original_api(endpoint, value=value)
        except RuntimeError as error:
            transient = ("EOF", "connection reset", "connection timed out", "TLS handshake timeout",
                         "HTTP 502", "HTTP 503", "HTTP 504")
            if value is not None or attempt == 2 or not any(word in str(error) for word in transient):
                raise
            print(f"Retrying GitHub read {endpoint}", flush=True)
            time.sleep(2 * (attempt + 1))


def archived(task, method):
    name = f"phase-v2322-{task.replace('_', '-')}-{method.lower()}-20261205-transport"
    return (ROOT / "runs" / name / "REMOTE_CLOSURE.json").is_file()


def note_closed(task, method):
    with (OUT / "CLOSED_ASSIGNMENTS").open("a") as stream:
        stream.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {task} {method}\n")


def recover_archive():
    task, method = TASKS[0], "DWA"
    assert not archived(task, method)
    scope = OUT / task / method / "drive"
    assert pub.read(scope / "RESULT.json")["development_pose_arrival"]
    assert all(pub.read(scope / label)["passed"] for label in (
        "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRACE_AUDIT.json", "PAIR_AUDIT.json"))
    proof = ROOT / "runs/phase-v2322-east-passage-offset-dwa-20261205-transport"
    assert proof.is_dir() and not any(proof.iterdir())
    assert 'EOF' in (OUT / "ORIGINAL_QUEUE.console").read_text()
    sync = pub.record.sync
    pub.record.sync = lambda paths, message: pub.record.readback(paths)
    try:
        with locks():
            pub.close(task, method)
    finally:
        pub.record.sync = sync
    note_closed(task, method)


def drive(task, method):
    scope = OUT / task / method
    assert not scope.exists() and not (ROOT / "REVIEW_PENDING").exists()
    slug = f"phase-v2322-{task.replace('_', '-')}-{method.lower()}"
    ros = ROOT / "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy"
    libs = ROOT / "runs/v856_nav2_foundation/rootfs/usr/lib/x86_64-linux-gnu"
    overlay = ROOT / "runs/v931_deadband_consistent_mppi/install"
    command = [
        str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", slug, "480s",
        "/usr/bin/env", f"LD_LIBRARY_PATH={ros / 'lib'}:{libs}:{overlay / 'lib'}",
        f"AMENT_PREFIX_PATH={overlay}:{ros}", "RMW_IMPLEMENTATION=rmw_fastrtps_cpp",
        "ROS_LOGGING_DISABLE_FILE_LOGGING=1",
        f"PHASE_HOST_NET_INODE={Path('/proc/self/ns/net').stat().st_ino}",
        "/usr/bin/aa-exec", "-p", "chatgpt", "--", str(ROOT / "run_phase.sh"),
        str(pub.HERE / "run.py"), "drive", task, method,
    ]
    subprocess.run(command, check=True)
    systemctl = ["systemctl", "--user"]
    unit = slug + ".service"
    pid = subprocess.run(systemctl + ["show", unit, "-p", "MainPID", "--value"],
                         capture_output=True, text=True).stdout.strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        start = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with (OUT / "OWNED_CHILD").open("a") as stream:
            stream.write(f"{slug} {pid} {start} {boot}\n")
    while subprocess.run(systemctl + ["is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    terminal = scope / "drive"
    terminal.mkdir(parents=True, exist_ok=True)
    with (scope / "SERVICE.console").open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"],
                       stdout=stream, check=True)
    if not any((terminal / name).is_file() for name in ("RESULT.json", "FAILURE.json")):
        pub.record.save(terminal / "FAILURE.json", pub.record.transport.encoded({
            "stage": "SERVICE_EXIT_WITHOUT_TERMINAL_RECORD", "actual_native": None,
            "recorded_native": None, "formal_task": False,
        }))
    with locks():
        pub.close(task, method)
    note_closed(task, method)
    if (terminal / "FAILURE.json").is_file():
        raise RuntimeError(f"V2322 physical record failed for {task} {method}")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert (OUT / "QUEUE_EXIT").read_text().strip() == "1"
    with (OUT / "CONTINUATION.once").open("x") as stream:
        stream.write(datetime.now().astimezone().isoformat() + "\n")
    recover_archive()
    paths = [Path(__file__).resolve(), OUT / "ORIGINAL_QUEUE.console"]
    with locks():
        pub.record.sync(paths, "Resume unused Phase static trials after GitHub read recovery")
        proof = pub.record.readback(paths)
        pub.record.save(OUT / "CONTINUATION_READBACK.json", pub.record.transport.encoded(proof))
    for task in TASKS:
        for method in METHODS:
            if archived(task, method):
                continue
            if method != "REFERENCE" and not (OUT / task / "PAIR_READBACK.json").is_file():
                break
            if datetime.now().astimezone() + timedelta(seconds=840) > deadline:
                return
            allocated = int(subprocess.check_output(
                ["du", "-s", "--block-size=1", str(OUT)], text=True).split()[0])
            if allocated + 384 * 1024**2 > 2 * 1024**3:
                return
            drive(task, method)


if __name__ == "__main__":
    original_api = pub.record.transport.api
    pub.record.transport.api = retried_read
    deadline = datetime.fromisoformat("2026-12-05T23:55:00+08:00")
    try:
        main()
    except BaseException:
        (OUT / "CONTINUATION_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "CONTINUATION_EXIT").write_text("0\n")
