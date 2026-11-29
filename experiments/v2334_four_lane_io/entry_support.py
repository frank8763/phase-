"""Transfer the SAME two flock descriptions through an isolated stdin socket.

The group owner retains both locks. A worker receives SCM_RIGHTS on stdin
after entering its mount/PID namespace; no fake affinity or PID lookup across
namespaces is needed. This is an entry building block, not a model launcher.
The caller must complete actual source/capacity admission and claim once
before launching workers, supervise their full close, then release the group.
"""
import array
import fcntl
import hashlib
import json
import os
from pathlib import Path
import socket
import stat

R = Path(__file__).resolve().parents[2]
LOCKS = ('runs/v648_static_unknown/execution.lock',
         'runs/v1643_formal_parent_metadata/OWNER.lock')
REVIEW = '4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
LANES = {'PSF': 0, 'PCBF': 1, 'SCCR': 2, 'PRIEST': 3}


def verify(fds):
    if len(fds) != 2 or len(set(fds)) != 2:
        raise ValueError('TWO_DISTINCT_ORIGINAL_LOCKS_REQUIRED')
    for name, fd in zip(LOCKS, fds):
        expected, actual = (R/name).lstat(), os.fstat(fd)
        if (not stat.S_ISREG(expected.st_mode)
                or not stat.S_ISREG(actual.st_mode)
                or (expected.st_dev, expected.st_ino) != (actual.st_dev, actual.st_ino)):
            raise ValueError('WRONG_LOCK_FILE_IDENTITY')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


class Group:
    def __init__(self):
        self.fds = []
        self.lanes = {}
        self.pending = {}
        self.token = os.urandom(32).hex()
        try:
            if hashlib.sha256((R/'REVIEW_PENDING').read_bytes()).hexdigest() != REVIEW:
                raise ValueError('REVIEW_CHANGED')
            for name in LOCKS:
                fd = os.open(R/name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
                self.fds.append(fd)
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            verify(self.fds)
        except BaseException:
            for fd in self.fds:
                os.close(fd)
            self.fds.clear()
            raise

    def endpoint(self, method):
        verify(self.fds)
        if method not in LANES or method in self.lanes or method in self.pending:
            raise ValueError('FRESH_REGISTERED_LANE_REQUIRED')
        parent, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        parent.settimeout(5)
        self.pending[method] = (parent, child)
        return child

    def attach(self, method, process):
        verify(self.fds)
        parent, child = self.pending.pop(method)
        # Track before sending, so an interrupted handshake cannot orphan an
        # untracked worker or permit early release of the shared global locks.
        self.lanes[method] = process
        child.close()
        packet = json.dumps(dict(method=method, cpu=LANES[method],
                                  token=self.token, lock_paths=LOCKS)).encode()
        try:
            sent = parent.sendmsg([packet], [(socket.SOL_SOCKET, socket.SCM_RIGHTS,
                                              array.array('i', self.fds))])
            if sent != len(packet):
                raise OSError('INCOMPLETE_LOCK_PACKET')
            ack = json.loads(parent.recv(8192))
            if (ack.get('token') != self.token or ack.get('method') != method
                    or ack.get('actual_cpu') != [LANES[method]]):
                raise ValueError('WRONG_LANE_LOCK_ACK')
            return ack
        finally:
            parent.close()

    def close(self):
        if self.pending or any(p.poll() is None for p in self.lanes.values()):
            raise RuntimeError('KEEP_GLOBAL_LOCKS_UNTIL_ALL_WORKERS_EXIT')
        verify(self.fds)
        for fd in self.fds:
            os.close(fd)
        self.fds.clear()


def receive(method):
    """Called before numerical imports; retain returned fds for worker life."""
    if method not in LANES or os.sched_getaffinity(0) != {LANES[method]}:
        raise ValueError('WRONG_REAL_LANE_CPU')
    sock = socket.socket(fileno=os.dup(0))
    sock.settimeout(5)
    fds = []
    try:
        raw, ancillary, flags, _ = sock.recvmsg(8192, socket.CMSG_SPACE(8),
                                               socket.MSG_CMSG_CLOEXEC)
        for level, kind, payload in ancillary:
            if level != socket.SOL_SOCKET or kind != socket.SCM_RIGHTS:
                raise ValueError('UNEXPECTED_LOCK_ANCILLARY')
            values = array.array('i')
            values.frombytes(payload)
            fds.extend(values)
        if flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC):
            raise ValueError('TRUNCATED_LOCK_TRANSFER')
        packet = json.loads(raw)
        if (packet.get('method') != method or packet.get('cpu') != LANES[method]
                or packet.get('lock_paths') != list(LOCKS)
                or len(packet.get('token', '')) != 64):
            raise ValueError('FOREIGN_LOCK_PACKET')
        verify(fds)
        ack = dict(method=method, token=packet['token'], actual_cpu=sorted(os.sched_getaffinity(0)),
                   namespace_pid=os.getpid(), start_ticks=Path('/proc/self/stat').read_text().split(') ', 1)[1].split()[19],
                   boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                   lock_identities=[dict(device=os.fstat(fd).st_dev, inode=os.fstat(fd).st_ino) for fd in fds])
        sock.send(json.dumps(ack).encode())
        return tuple(fds), ack
    except BaseException:
        for fd in fds:
            os.close(fd)
        raise
    finally:
        sock.close()


def client_source():
    """Actual existing client seams; caller supplies a cold-reserved Journal.

No optimizer/control computation is changed. The returned body must enter the
new source/derived-code manifest before use; this function grants no authority.
"""
    from experiments.v2302_integrated_psf_capability.peer import client_source as original
    raw = original().decode()
    def change(old, new):
        nonlocal raw
        if raw.count(old) != 1:
            raise ValueError('EXACT_CLIENT_IO_SEAM_CHANGED')
        raw = raw.replace(old, new, 1)
    change(' def __init__(self,save,frame):\n',
           ' def __init__(self,save,frame,*,console):\n  self.console=console\n')
    change('    data=os.read(key.fileobj.fileno(),16384)',
           "    limit=self.console.next_read_limit\n"
           "    if limit==0:raise ValueError('CONSOLE_LIMIT_BEFORE_READ_UNREAD_UNKNOWN')\n"
           '    data=os.read(key.fileobj.fileno(),limit)')
    change("self.save(f'FILTER_CONSOLE_CHUNK_{self.log_chunks:06d}.json',dict(hex=data.hex(),stream_fd=key.fileobj.fileno()))",
           'self.console.append(0 if key.fileobj is self.p.stdout else 1,data)')
    change("dict(lossless_packed_chunks=self.log_chunks,bytes=self.log_bytes,sha256=self.log_digest.hexdigest(),returncode=self.p.returncode,queries=self.calls,identity=self.identity)",
           "dict(lossless_journal=self.console.close(),original_reads=self.log_chunks,bytes=self.log_bytes,sha256=self.log_digest.hexdigest(),returncode=self.p.returncode,queries=self.calls,identity=self.identity,stream_fd_by_channel=[self.p.stdout.fileno(),self.p.stderr.fileno()])")
    return raw.encode()
