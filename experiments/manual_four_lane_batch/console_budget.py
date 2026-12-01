"""Lossless peer console with a stored-byte quota instead of a read-byte cap."""

from hashlib import sha256
import struct
import zlib

from experiments.v2334_four_lane_io.console import BLOCK, MAX_READ, Journal as Original
from experiments.manual_four_lane_batch.large_console import MAX_FILE_BYTES


MAGIC = b'PHLOG02\n'
HEADER = struct.Struct('<BII')
FOOTER_BYTES = HEADER.size + 32


def _framed_bytes(count):
    return HEADER.size + count + (count+3)//4 + 32


def _decode(payload, size):
    decoder = zlib.decompressobj()
    raw = decoder.decompress(payload, size+1)
    if len(raw) != size or not decoder.eof or decoder.unused_data:
        raise ValueError('CONSOLE_STORED_BLOCK_COMPRESSION')
    return raw


class Journal(Original):
    """Retain both streams and each OS read boundary through the old quota file."""

    def __init__(self, stream, *, sync=None, stored_cap=MAX_FILE_BYTES):
        if type(stored_cap) is not int or not len(MAGIC)+FOOTER_BYTES+_framed_bytes(1) <= stored_cap <= MAX_FILE_BYTES:
            raise ValueError('CONSOLE_STORED_CAPACITY')
        self.stored_cap = stored_cap
        self.chain = bytes(32)
        super().__init__(stream, sync=sync)

    def _write(self, raw):
        if not self.written:
            raw = MAGIC
        if self.written+len(raw) > self.stored_cap:
            raise ValueError('CONSOLE_STORED_CAPACITY')
        super()._write(raw)

    @property
    def next_read_limit(self):
        if self.closed or self.poisoned:
            raise ValueError('CONSOLE_CLOSED_OR_IO_FAILED')
        # Never read bytes whose raw framing and footer cannot fit. Bound a
        # read to the current block so the worst increment has one header.
        current = len(self.data)
        remaining = self.stored_cap-self.written-FOOTER_BYTES
        # Invert n + ceil(n/4), then account for the block header and hash.
        maximum = max(0, (remaining-HEADER.size-32)*4//5)
        return max(0, min(MAX_READ, BLOCK-current, maximum-current))

    def _emit(self):
        count = len(self.data)
        if not count:
            return
        raw = bytes(self.data) + self.flags[:(count+3)//4]
        zipped = zlib.compress(raw, level=3)
        codec, payload = (2, zipped) if len(zipped)<len(raw) else (1, raw)
        self._block(codec, count, payload)
        self.blocks += 1
        self.data.clear()
        self.flags[:] = b'\0' * len(self.flags)

    def _block(self, codec, count, payload):
        header = HEADER.pack(codec, count, len(payload))
        digest = sha256(self.chain+header+payload).digest()
        self._write(header+payload+digest)
        self.chain = digest

    def close(self):
        if self.closed or self.poisoned:
            raise ValueError('CONSOLE_CLOSE_REQUIRES_HEALTHY_ONCE')
        self._emit()
        self._block(0, 0, b'')
        self.poisoned = True
        self.stream.flush()
        self.sync()
        self.closed, self.poisoned = True, False
        return dict(format='PHLOG02', data_bytes=self.total, reads=self.reads, blocks=self.blocks,
                    file_bytes=self.written, file_sha256=self.file_sha.hexdigest(),
                    observed_bytes_sha256=self.raw_sha.hexdigest(), stream_bytes=self.stream_bytes,
                    stream_sha256=[h.hexdigest() for h in self.stream_sha],
                    original_read_boundaries_preserved=True, unread_peer_output_complete=None)


def reads(stream, *, stored_cap=MAX_FILE_BYTES):
    """Independent streaming decoder. Reject missing footer and corrupt reads."""
    def exact(size):
        if stream.tell()+size > stored_cap:
            raise ValueError('CONSOLE_STORED_CAPACITY')
        raw = stream.read(size)
        if len(raw) != size:
            raise ValueError('CONSOLE_STORED_TRUNCATED')
        return raw

    if exact(len(MAGIC)) != MAGIC:
        raise ValueError('CONSOLE_STORED_MAGIC')
    chain = bytes(32)
    final_block = False
    pending = bytearray()
    channel = None
    while True:
        header = exact(HEADER.size)
        codec, count, size = HEADER.unpack(header)
        if codec == 0:
            if count or size or pending or exact(32)!=sha256(chain+header).digest() or stream.read(1):
                raise ValueError('CONSOLE_STORED_FOOTER')
            return
        raw_size = count+(count+3)//4
        if (final_block or codec not in (1,2) or not 0 < count <= BLOCK
                or not 0 < size <= raw_size or (codec == 1 and size != raw_size)):
            raise ValueError('CONSOLE_STORED_BLOCK_HEADER')
        data = exact(size)
        chain = sha256(chain+header+data).digest()
        if exact(32) != chain:
            raise ValueError('CONSOLE_STORED_BLOCK_SHA')
        raw = _decode(data, raw_size) if codec == 2 else data
        flags = memoryview(raw)[count:]
        if count%4 and flags[-1] >> (2*(count%4)):
            raise ValueError('CONSOLE_STORED_NONZERO_PADDING')
        final_block = count<BLOCK
        for i in range(count):
            flag = (flags[i//4] >> (2*(i%4))) & 3
            if channel is None:
                channel = flag & 1
            if (flag & 1) != channel or len(pending) >= MAX_READ:
                raise ValueError('CONSOLE_STORED_READ_BOUNDARY')
            pending.append(raw[i])
            if flag & 2:
                yield channel, bytes(pending)
                pending.clear()
                channel = None
