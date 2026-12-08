"""Own the single bounded G2 entry service and preserve its terminal state."""

from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2858_confirmation_g2_entry"
UNIT = "phase-v2858-confirmation-g2-model-entry"
CTL = ["systemctl", "--user"]


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def state():
    result = subprocess.run(
        [*CTL, "show", UNIT, "-p", "LoadState,ActiveState,MainPID,Result,ExecMainStatus"],
        capture_output=True, text=True, timeout=10,
    )
    return dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)


def record_owner(service):
    pid = int(service.get("MainPID", 0))
    stat = Path(f"/proc/{pid}/stat")
    try:
        start_ticks = int(stat.read_text().rsplit(")", 1)[1].split()[19])
    except (FileNotFoundError, ProcessLookupError):
        return
    boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    write(OUT / "OWNED_CHILD", {"unit": UNIT, "pid": pid, "start_ticks": start_ticks, "boot_id": boot_id})


def invoke():
    rootfs = ROOT / "runs/v856_nav2_foundation/rootfs"
    ros = rootfs / "opt/ros/jazzy"
    overlay = ROOT / "runs/v931_deadband_consistent_mppi/install"
    subprocess.run(
        [
            str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", UNIT, "240s",
            "/usr/bin/env", f"LD_LIBRARY_PATH={ros / 'lib'}:{rootfs / 'usr/lib/x86_64-linux-gnu'}:{overlay / 'lib'}",
            f"AMENT_PREFIX_PATH={overlay}:{ros}", "RMW_IMPLEMENTATION=rmw_fastrtps_cpp",
            "ROS_LOGGING_DISABLE_FILE_LOGGING=1",
            f"PHASE_HOST_NET_INODE={Path('/proc/self/ns/net').stat().st_ino}",
            "/usr/bin/aa-exec", "-p", "chatgpt", "--", str(ROOT / "run_phase.sh"), str(HERE / "check.py"),
        ],
        check=True, timeout=15,
    )
    deadline = time.monotonic() + 280
    while time.monotonic() < deadline:
        service = state()
        if int(service.get("MainPID", 0)) and not (OUT / "OWNED_CHILD").exists():
            record_owner(service)
        if service.get("ActiveState") not in ("active", "activating", "deactivating", "reloading"):
            return service
        time.sleep(1.)
    raise TimeoutError("Phase G2 entry service exceeded its supervision window")


def interrupted(signum, frame):
    raise SystemExit(128 + signum)


def main():
    assert os.sched_getaffinity(0) == {5}
    assert (OUT / "SOURCE_READBACK.json").is_file()
    signal.signal(signal.SIGTERM, interrupted)
    gate = ROOT / "REVIEW_PENDING"
    backup = OUT / "PRIOR_REVIEW_GATE"
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert not backup.exists() and state().get("ActiveState") in (None, "inactive")
        now = datetime.now(timezone.utc).isoformat()
        write(OUT / "QUEUE.once", {"unit": UNIT, "claimed_utc": now, "g2_cpu2_cap_seconds": 43200,
                                  "this_cpu2_cap_seconds": 240, "formal_assignments": 0})
        gate.rename(backup)
    terminal = {"return_code": 1, "formal_assignments": 0}
    try:
        terminal["service"] = invoke()
        result = OUT / "drive/RESULT.json"
        if result.exists():
            terminal["result"] = json.loads(result.read_bytes())["status"]
            terminal["return_code"] = int(terminal["result"] != "ACTUAL_G2_ENTRY_CHECK_PASSED")
    finally:
        if state().get("ActiveState") in ("active", "activating", "deactivating", "reloading"):
            subprocess.run([*CTL, "stop", UNIT], check=True, timeout=30)
        if not gate.exists():
            with gate.open("xb") as stream:
                stream.write(backup.read_bytes())
        with (OUT / "SERVICE.console").open("x") as stream:
            subprocess.run(["journalctl", "--user", "-u", UNIT, "--no-pager", "-o", "cat"],
                           stdout=stream, timeout=15, check=False)
        write(OUT / "QUEUE_EXIT", terminal)
    return terminal["return_code"]


if __name__ == "__main__":
    raise SystemExit(main())
