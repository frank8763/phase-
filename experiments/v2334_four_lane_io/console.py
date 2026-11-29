"""Lossless bounded console framing for the newly authorized four-lane entry.

Two flag bits per byte preserve stream identity AND every original read end.
The bound is independent of OS read fragmentation; no compression assumed.
The caller must reserve MAX_FILE_BYTES plus its original open/terminal debits,
open through the original quota boundary, and close this journal in finally.
This module does not grant model authority or certify the rest of the writer.
"""
import hashlib
import os
import struct

MAGIC = b'PHLOG01\n'
BLOCK = 65536
MAX_READ = 16384
MAX_DATA = 32 * 1024**2
MAX_FILE_BYTES = len(MAGIC) + MAX_DATA + MAX_DATA // 4 + 4 * (MAX_DATA // BLOCK)


class Journal:
    def __init__(self, stream, *, sync=None):
        self.stream = stream
        self.sync = sync or (lambda: os.fsync(stream.fileno()))
        self.data = bytearray()
        self.flags = bytearray(BLOCK // 4)
        self.total = self.reads = self.blocks = self.written = 0
        self.closed = self.poisoned = False
        self.raw_sha = hashlib.sha256()
        self.file_sha = hashlib.sha256()
        self.stream_sha = [hashlib.sha256(), hashlib.sha256()]
        self.stream_bytes = [0, 0]
        self._write(MAGIC)

    @property
    def next_read_limit(self):
        if self.closed or self.poisoned:
            raise ValueError('CONSOLE_CLOSED_OR_IO_FAILED')
        return min(MAX_READ, MAX_DATA-self.total)

    def _write(self, raw):
        self.poisoned = True
        if self.written + len(raw) > MAX_FILE_BYTES:
            raise ValueError('CONSOLE_FILE_BOUND')
        if self.stream.write(raw) != len(raw):
            raise OSError('CONSOLE_SHORT_WRITE')
        self.file_sha.update(raw)
        self.written += len(raw)
        self.poisoned = False

    def _emit(self):
        n = len(self.data)
        if n:
            self._write(struct.pack('<I', n) + self.data + self.flags[:(n+3)//4])
            self.blocks += 1
            self.data.clear()
            self.flags[:] = b'\0' * len(self.flags)

    def append(self, channel, raw):
        if type(channel) is not int or channel not in (0, 1):
            raise ValueError('STDOUT_OR_STDERR_CHANNEL_REQUIRED')
        if type(raw) is not bytes or not 0 < len(raw) <= self.next_read_limit:
            raise ValueError('READ_MUST_BE_BOUNDED_BEFORE_OS_READ')
        # Mark incomplete until all bytes have been accepted; failed writes
        # cannot be retried and cannot produce a completed-journal claim.
        self.poisoned = True
        try:
            for offset, byte in enumerate(raw):
                i = len(self.data)
                flag = channel | (2 if offset == len(raw)-1 else 0)
                self.flags[i//4] |= flag << (2*(i % 4))
                self.data.append(byte)
                if len(self.data) == BLOCK:
                    self._emit()
        except BaseException:
            self.poisoned = True
            raise
        self.total += len(raw)
        self.reads += 1
        self.raw_sha.update(raw)
        self.stream_sha[channel].update(raw)
        self.stream_bytes[channel] += len(raw)
        self.poisoned = False

    def close(self):
        if self.closed or self.poisoned:
            raise ValueError('CONSOLE_CLOSE_REQUIRES_HEALTHY_ONCE')
        self._emit()
        self.poisoned = True
        self.stream.flush()
        self.sync()
        self.closed, self.poisoned = True, False
        return dict(format='PHLOG01', data_bytes=self.total, reads=self.reads,
                    blocks=self.blocks, file_bytes=self.written,
                    file_sha256=self.file_sha.hexdigest(),
                    observed_bytes_sha256=self.raw_sha.hexdigest(),
                    stream_bytes=self.stream_bytes,
                    stream_sha256=[h.hexdigest() for h in self.stream_sha],
                    original_read_boundaries_preserved=True,
                    unread_peer_output_complete=None)


def reads(stream):
    """Decode exact ordered (channel, original os.read bytes) records."""
    def exact(n):
        raw = stream.read(n)
        if len(raw) != n:
            raise ValueError('TRUNCATED_CONSOLE')
        return raw
    if exact(len(MAGIC)) != MAGIC:
        raise ValueError('CONSOLE_MAGIC')
    pending = bytearray()
    channel = None
    total = 0
    final = False
    while True:
        header = stream.read(4)
        if not header:
            break
        if final or len(header) != 4:
            raise ValueError('CONSOLE_BLOCK_ORDER')
        n, = struct.unpack('<I', header)
        if not 0 < n <= BLOCK or total+n > MAX_DATA:
            raise ValueError('CONSOLE_BLOCK_BOUND')
        data, flags = exact(n), exact((n+3)//4)
        if n % 4 and flags[-1] >> (2*(n % 4)):
            raise ValueError('CONSOLE_NONZERO_PADDING')
        total += n
        final = n < BLOCK
        for i, byte in enumerate(data):
            flag = (flags[i//4] >> (2*(i % 4))) & 3
            if channel is None:
                channel = flag & 1
            if (flag & 1) != channel or len(pending) >= MAX_READ:
                raise ValueError('CONSOLE_READ_BOUNDARY_OR_CHANNEL')
            pending.append(byte)
            if flag & 2:
                yield channel, bytes(pending)
                pending.clear()
                channel = None
    if pending:
        raise ValueError('CONSOLE_INCOMPLETE_READ')


KEY = 'four-lane-complete-console'
HOLD_BYTES = ((MAX_FILE_BYTES+4095)//4096)*4096 + 8192


def reserve(quota):
    if quota.grant is not None or KEY in quota.holds:
        raise ValueError('CONSOLE_COLD_HOLD_BEFORE_MODEL_REQUIRED')
    quota.hold(KEY, HOLD_BYTES)


class QuotaFile:
    """One original-boundary file, with a shrinking unwritten-byte hold.

Keep this key OUT of capacity.RESERVED_KEYS: its charges remain inside the
existing 80 MiB other-IO counter. No full-lifetime spend scope is installed.
"""
    def __init__(self, quota, path):
        from pathlib import Path
        self.quota, self.path = quota, Path(path)
        self.remaining = HOLD_BYTES
        if (quota.holds.get(KEY) != HOLD_BYTES or self.path.exists()
                or not self.path.is_relative_to(quota.output)):
            raise ValueError('EXACT_COLD_CONSOLE_HOLD_AND_NEW_OUTPUT_REQUIRED')
        with quota.spend(KEY):
            self.stream = self.path.open('xb')
        self._consume(8192)

    def _consume(self, size):
        self.remaining -= size
        if self.remaining < 0:
            raise ValueError('CONSOLE_RESERVED_DEBIT_EXCEEDED')
        self.quota.hold(KEY, self.remaining)

    def write(self, raw):
        with self.quota.spend(KEY):
            n = self.stream.write(raw)
        self._consume(len(raw))
        return n

    def flush(self):
        self.stream.flush()

    def sync(self):
        # The original WriteProxy deliberately hides writable file descriptors.
        # Fsync an independently reopened read-only description instead.
        self.flush()
        with self.path.open('rb') as f:
            os.fsync(f.fileno())
        fd = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def close(self):
        self.stream.close()
        self.quota.release(KEY)
