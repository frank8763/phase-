"""Test the original saved G2 decision with the pinned ROS mount."""

from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
PREVIOUS = ROOT / "runs/v2862_confirmation_g2_d101_mppi"
sys.path.insert(0, str(ROOT))
from experiments.v2862_confirmation_g2_d101_mppi import check as original


def mounted_query(request):
    rootfs = ROOT / "runs/v856_nav2_foundation/rootfs"
    overlay = ROOT / "runs/v931_deadband_consistent_mppi/install"
    command = [
        "/usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all",
        "--ro-bind", "/", "/", "--ro-bind", str(ROOT / "runs"), str(ROOT / "runs"),
        "--ro-bind", str(rootfs / "opt"), "/opt",
        "--tmpfs", "/tmp", "--proc", "/proc", "--dev", "/dev", "--setenv", "HOME", "/tmp",
        "--setenv", "AMENT_PREFIX_PATH", f"{overlay}:/opt/ros/jazzy",
        "--setenv", "LD_LIBRARY_PATH", f"/opt/ros/jazzy/lib:{overlay / 'lib'}:{rootfs / 'usr/lib/x86_64-linux-gnu'}",
        "--setenv", "ROS_LOCALHOST_ONLY", "1", "--setenv", "ROS_DOMAIN_ID", "232",
        "--setenv", "LD_PRELOAD", str(original.SAMPLER), "--setenv", "PHASE_COHERENT_NOISE", "1",
        sys.executable, "-B", str(HERE / "peer.py"),
    ]
    proc = subprocess.run(command, input=original.entry.inputs.encode(request), capture_output=True, timeout=35)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors="replace")[-6000:])
    reply, = [line for line in proc.stdout.decode().splitlines() if line.startswith("PHASE_MPPI_RESULT ")]
    return json.loads(reply.removeprefix("PHASE_MPPI_RESULT "))


def worker():
    original.native_query = mounted_query
    original.work()


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    with ExitStack() as stack:
        for name in ("v1643_formal_parent_metadata/OWNER.lock", "v648_static_unknown/execution.lock"):
            lock = stack.enter_context((ROOT / "runs" / name).open("rb"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        read, save = original.entry.inputs.read, original.entry.save
        for name, digest in read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        assert read(PREVIOUS / "QUEUE_EXIT")["return_code"] == 1
        drive = OUT / "drive"
        drive.mkdir()
        result = {"vehicle_steps": 0, "replay_steps": 0, "formal_assignments": 0,
                  "method_capability_pass_credited": False}
        try:
            budget = original.entry.DecisionBudget()
            request = (PREVIOUS / "drive/DECISION_INPUT.json").read_bytes()
            data = budget.worker([sys.executable, "-B", str(HERE / "check.py"), "worker"], data=request)
            reply = json.loads(data)
            result.update(reply=reply, saved_input_sha256=hashlib.sha256(request).hexdigest())
            assert reply["proposal"]["seed"]["seeded_before_constructor"] is True
            assert reply["proposal"]["coherent_interposition"] and reply["proposal"]["readonly_runs"]
            assert reply["proposal"]["solver_calls"] == 1
            result["original_loader_seed_verified"] = True
            result["saved_command_certified"] = reply["selected"] is not None
            result["status"] = "ACTUAL_G2_ENTRY_CHECK_PASSED"
            save(drive / "RESULT.json", result)
        except Exception as error:
            message = getattr(error, "stderr", None)
            result.update(error=f"{type(error).__name__}: {error}",
                          detail=message.decode(errors="replace")[-7000:] if message else None)
            save(drive / "FAILURE.json", result)
            raise


if __name__ == "__main__":
    if sys.argv[1:] == ["worker"]:
        worker()
    else:
        main()
