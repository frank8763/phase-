"""Bounded V2907 actor-peer repair: explicit stdin pipe, then immediate EOF.

The frozen ActorPeer is imported unchanged.  This wrapper only changes process
startup plumbing; it does not change the socket protocol, feature dimensions,
weights, action arithmetic, timeout, or source admission checks.
"""

import os
import signal
import socket
import subprocess

from experiments.v2907_sccr_direct_pair.actor_peer import ActorPeer as FrozenActorPeer


class ActorPeer(FrozenActorPeer):
    """Use an anonymous pipe and close its parent writer to deliver EOF."""

    def __init__(self, argv, log, episode_id):
        self.episode_id = episode_id
        self.budget = None
        self.initialized = False
        self.connection, child = socket.socketpair()
        self.process = None
        try:
            with child:
                self.process = subprocess.Popen(
                    [*argv, str(child.fileno())], pass_fds=(child.fileno(),),
                    stdin=subprocess.PIPE, stdout=log, stderr=log,
                    start_new_session=True,
                )
                if self.process.stdin is None:
                    raise RuntimeError("explicit actor stdin pipe was not created")
                self.process.stdin.close()
                self.process.stdin = None
        except BaseException:
            self.connection.close()
            if self.process is not None and self.process.poll() is None:
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait(timeout=2.)
            raise
