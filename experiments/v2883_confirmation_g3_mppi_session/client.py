"""Bound the persistent MPPI worker's byte exchange by the common deadline."""

import json
import os
import selectors
import signal
import subprocess
import sys

from peer import PREFIX, ROOT, HERE, native
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionTimeout

MAX_REPLY_BYTES = 1 << 20
MAX_REQUEST_BYTES = 1 << 20


def peer_command():
    rootfs = ROOT / "runs/v856_nav2_foundation/rootfs"
    overlay = ROOT / "runs/v931_deadband_consistent_mppi/install"
    return [
        "/usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all",
        "--ro-bind", "/", "/", "--ro-bind", str(ROOT / "runs"), str(ROOT / "runs"),
        "--ro-bind", str(rootfs / "opt"), "/opt",
        "--tmpfs", "/tmp", "--proc", "/proc", "--dev", "/dev", "--setenv", "HOME", "/tmp",
        "--setenv", "AMENT_PREFIX_PATH", f"{overlay}:/opt/ros/jazzy",
        "--setenv", "LD_LIBRARY_PATH", f"/opt/ros/jazzy/lib:{overlay / 'lib'}:{rootfs / 'usr/lib/x86_64-linux-gnu'}",
        "--setenv", "ROS_LOCALHOST_ONLY", "1", "--setenv", "ROS_DOMAIN_ID", "232",
        "--setenv", "LD_PRELOAD", str(native.SAMPLER), "--setenv", "PHASE_COHERENT_NOISE", "1",
        sys.executable, "-B", str(HERE / "peer.py"),
    ]


class Client:
    def __init__(self, log, command=None):
        self.log = log
        self.process = subprocess.Popen(peer_command() if command is None else command,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
                                        start_new_session=True, bufsize=0)
        self.in_fd = self.process.stdin.fileno()
        self.out_fd = self.process.stdout.fileno()
        os.set_blocking(self.in_fd, False)
        os.set_blocking(self.out_fd, False)
        self.pending = bytearray()
        self.seeded = False

    def _reply(self):
        prefix = PREFIX.encode()
        while (end := self.pending.find(b"\n")) >= 0:
            line = bytes(self.pending[:end])
            del self.pending[:end + 1]
            if line.startswith(prefix):
                return json.loads(line[len(prefix):])
            self.log.write(line + b"\n")
        return None

    def exchange(self, message, budget):
        request = (json.dumps(message, separators=(",", ":"), allow_nan=False) + "\n").encode()
        if len(request) > MAX_REQUEST_BYTES:
            raise ValueError("MPPI request exceeded its frame limit")
        if self.process.poll() is not None:
            raise RuntimeError("MPPI peer exited before request")
        remaining = memoryview(request)
        try:
            with selectors.DefaultSelector() as events:
                events.register(self.in_fd, selectors.EVENT_WRITE)
                events.register(self.out_fd, selectors.EVENT_READ)
                while True:
                    budget.remaining()
                    reply = self._reply()
                    if reply is not None:
                        if remaining:
                            raise RuntimeError("MPPI peer replied before receiving the request")
                        return reply
                    if len(self.pending) > MAX_REPLY_BYTES:
                        raise ValueError("MPPI reply exceeded its frame limit")
                    for ready, _ in events.select(budget.remaining()):
                        try:
                            if ready.fd == self.in_fd:
                                remaining = remaining[os.write(self.in_fd, remaining):]
                                if not remaining:
                                    events.unregister(self.in_fd)
                            else:
                                chunk = os.read(self.out_fd, 65536)
                                if not chunk:
                                    raise RuntimeError("MPPI peer closed its response stream")
                                self.pending.extend(chunk)
                        except BlockingIOError:
                            continue
        except (DecisionTimeout, ValueError, OSError, RuntimeError):
            self.close(terminate=True)
            raise

    def start(self, seed, budget):
        if self.seeded:
            raise RuntimeError("This episode's MPPI session is already initialized")
        reply = self.exchange({"seed": seed}, budget)
        witnessed_seed = reply.get("seed", {})
        if (reply.get("status") != "ready" or witnessed_seed.get("seeded_before_constructor") is not True
                or any(witnessed_seed.get(key) != value for key, value in seed.items())):
            self.close(terminate=True)
            raise RuntimeError("The native peer did not verify the registered seed")
        self.seeded = True
        return reply

    def solve(self, request, budget):
        if not self.seeded:
            raise RuntimeError("MPPI session is not initialized")
        reply = self.exchange(request, budget)
        if reply.get("tick") != request["tick"]:
            self.close(terminate=True)
            raise RuntimeError("MPPI reply does not match the decision tick")
        return reply

    def close(self, *, terminate=False):
        self.process.stdin.close()
        if not terminate:
            try:
                self.process.wait(timeout=2.)
            except subprocess.TimeoutExpired:
                terminate = True
        if terminate and self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.process.wait(timeout=2.)
        self.process.stdout.close()
