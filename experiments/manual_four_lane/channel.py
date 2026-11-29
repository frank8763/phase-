"""Owned request/ack stream with the full registered 11,520 control slots."""
import hashlib
import json
import os
import socket
import stat


class FrameChannel:
    def __init__(self, *, maximum_frames=11520):
        if type(maximum_frames) is not int or not 1 <= maximum_frames <= 11520:
            raise ValueError('FRAME_CHANNEL_REGISTERED_COUNT')
        self.parent, self.child = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        for endpoint in (self.parent, self.child):
            endpoint.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 65536)
            endpoint.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
        self.parent.settimeout(10.)
        self.pid, self.maximum = os.getpid(), maximum_frames
        self.frames = self.bytes = 0
        self.pending = None
        self.closed = self.poisoned = False
        row = os.fstat(self.parent.fileno())
        if not stat.S_ISSOCK(row.st_mode):
            raise ValueError('FRAME_CHANNEL_NOT_SOCKET')
        self.identity = row.st_dev, row.st_ino

    def _guard(self):
        if os.getpid() != self.pid or self.closed or self.poisoned:
            raise ValueError('FRAME_CHANNEL_OWNER_CLOSED_POISONED')
        row = os.fstat(self.parent.fileno())
        if not stat.S_ISSOCK(row.st_mode) or (row.st_dev, row.st_ino) != self.identity:
            raise ValueError('FRAME_CHANNEL_FD_IDENTITY')

    def detach_child_endpoint(self):
        self._guard()
        self.child.close()

    def send(self, value):
        self._guard()
        if self.pending is not None or self.frames >= self.maximum:
            raise ValueError('FRAME_CHANNEL_INFLIGHT_OR_COUNT')
        self.poisoned = True
        raw = json.dumps(value, allow_nan=False).encode()+b'\n'
        if len(raw) > 1024**2:
            raise ValueError('FRAME_CHANNEL_BYTE_CAP')
        proof = dict(sequence=self.frames, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        self.parent.sendall(raw)
        self.frames += 1
        self.bytes += len(raw)
        self.pending = proof
        self.poisoned = False
        return dict(proof)

    def acknowledge(self, proof):
        self._guard()
        if self.pending is None or proof != self.pending:
            raise ValueError('FRAME_CHANNEL_WRONG_ACK')
        self.pending = None

    def finish_input(self):
        self._guard()
        if self.pending is not None:
            raise ValueError('FRAME_CHANNEL_REQUEST_INFLIGHT')
        self.parent.shutdown(socket.SHUT_WR)

    def close(self):
        if self.closed:
            return
        if os.getpid() != self.pid:
            raise ValueError('FRAME_CHANNEL_FOREIGN_OWNER')
        self.closed = True
        self.parent.close()
        self.child.close()
