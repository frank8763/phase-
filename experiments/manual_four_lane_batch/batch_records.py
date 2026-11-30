"""Bounded lossless records for a new Phase source.

Names address bytes, so a logical record needs no separate inode. The caller
must flush before applying commands that depend on the records. A close seal
is required for a complete audit. This module grants no execution authority.
"""

import fnmatch
from hashlib import sha256
import re
import struct
import zlib


MAGIC = b'PHBATCH1'
HEADER = struct.Struct('<BIIH')
ENTRY = struct.Struct('<HI32s')
SEAL = struct.Struct('<II')
BLOCK_RAW = 4 * 1024**2
MAX_RECORDS = 196608
MAX_ROWS = 256
MAX_NAME = 128
OPEN_DEBIT = 8192
NAME = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}')
SEALED_BYTES = HEADER.size + SEAL.size + 32


def _valid_name(name):
    return type(name) is str and NAME.fullmatch(name) is not None


def _read(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise ValueError('TRUNCATED_BATCH_RECORD')
    return data


def _decode(raw):
    cursor = 0
    while cursor < len(raw):
        if len(raw) - cursor < ENTRY.size:
            raise ValueError('TRUNCATED_BATCH_ENTRY')
        n, size, digest = ENTRY.unpack_from(raw, cursor)
        cursor += ENTRY.size
        end = cursor + n + size
        if not 0 < n <= MAX_NAME or end > len(raw):
            raise ValueError('INVALID_BATCH_ENTRY_WIDTH')
        name = raw[cursor:cursor+n].decode('ascii')
        data = raw[cursor+n:end]
        if not _valid_name(name) or sha256(data).digest() != digest:
            raise ValueError('BATCH_MEMBER_IDENTITY_OR_SHA')
        yield name, data
        cursor = end


def _inflate(data, size):
    decoder = zlib.decompressobj()
    raw = decoder.decompress(data, size + 1)
    if len(raw) != size or not decoder.eof or decoder.unused_data:
        raise ValueError('INVALID_BATCH_COMPRESSION')
    return raw


class Block:
    """Immutable index row with canonical module code and no generated exec."""
    __slots__ = ('offset', 'size', 'raw_size', 'codec', 'digest')

    def __init__(self, offset, size, raw_size, codec, digest):
        for name, value in zip(self.__slots__, (offset, size, raw_size, codec, digest)):
            object.__setattr__(self, name, value)

    def __setattr__(self, name, value):
        raise AttributeError('IMMUTABLE_BATCH_BLOCK')

    def __delattr__(self, name):
        raise AttributeError('IMMUTABLE_BATCH_BLOCK')

    def __eq__(self, other):
        if type(other) is not type(self):
            return NotImplemented
        return all(getattr(self, name) == getattr(other, name) for name in self.__slots__)

    def __hash__(self):
        return hash(tuple(getattr(self, name) for name in self.__slots__))


class BlockLookup:
    """Random reads use an index of previously verified blocks."""

    def __init__(self, stream):
        self.stream = stream
        self.index = {}
        self.cache = None

    def read(self, name):
        block = self.index[name]
        if self.cache is None or self.cache[0] != block:
            self.stream.seek(block.offset)
            data = _read(self.stream, block.size)
            if sha256(data).digest() != block.digest:
                raise ValueError('BATCH_CHANGED_AFTER_VERIFY')
            raw = _inflate(data, block.raw_size) if block.codec == 2 else data
            self.cache = block, dict(_decode(raw))
        return self.cache[1][name]

    def names(self, pattern='*'):
        return sorted(name for name in self.index if fnmatch.fnmatchcase(name, pattern))


class Reader(BlockLookup):
    """Verify the chain, seal and all members before exposing the name index."""

    def __init__(self, stream, *, byte_cap, record_cap=MAX_RECORDS):
        super().__init__(stream)
        self.blocks = 0
        self.chain = bytes(32)
        self.bytes = 0
        if _read(stream, len(MAGIC)) != MAGIC:
            raise ValueError('BATCH_MAGIC')
        while self._next(byte_cap, record_cap):
            pass
        if stream.read(1):
            raise ValueError('BATCH_TRAILING_DATA')
        self.bytes = stream.tell()

    def _next(self, cap, records):
        header = _read(self.stream, HEADER.size)
        codec, size, raw_size, count = HEADER.unpack(header)
        if self.stream.tell() + size + 32 > cap:
            raise ValueError('BATCH_SIZE_BOUND')
        terminal = codec == 0
        if terminal:
            if (size, raw_size, count) != (SEAL.size, 0, 0):
                raise ValueError('BATCH_SEAL_SHAPE')
        elif (codec not in (1, 2) or not 0 < size <= raw_size <= BLOCK_RAW
                or not 0 < count <= MAX_ROWS or len(self.index) + count > records
                or (codec == 1 and size != raw_size)):
            raise ValueError('BATCH_HEADER_DOMAIN')
        offset = self.stream.tell()
        data = _read(self.stream, size)
        check = sha256(self.chain + header + data).digest()
        if _read(self.stream, 32) != check:
            raise ValueError('BATCH_CHAIN_SHA')
        self.chain = check
        if terminal:
            if SEAL.unpack(data) != (self.blocks, len(self.index)):
                raise ValueError('BATCH_SEAL_COUNTS')
            return False
        raw = _inflate(data, raw_size) if codec == 2 else data
        block = Block(offset, size, raw_size, codec, sha256(data).digest())
        names = [name for name, _ in _decode(raw)]
        if len(names) != count or len(set(names)) != count:
            raise ValueError('BATCH_MEMBER_COUNT_OR_DUPLICATE')
        for name in names:
            if name in self.index:
                raise ValueError('BATCH_REPEATED_NAME')
            self.index[name] = block
        self.blocks += 1
        return True

class Writer:
    """One intercepted output stream, with space for the seal reserved first."""

    def __init__(self, stream, *, byte_cap, record_cap=MAX_RECORDS, level=6,
                 reserve_final_batch=False, sync=None):
        reserve = (HEADER.size + BLOCK_RAW + 32) if reserve_final_batch else 0
        if (not len(MAGIC) + SEALED_BYTES + reserve <= byte_cap
                or not 0 < record_cap <= MAX_RECORDS):
            raise ValueError('BATCH_WRITER_CAP')
        self.stream = stream
        self.sync = sync
        self.cap = byte_cap
        self.live_cap = byte_cap - reserve
        self.record_cap = record_cap
        self.level = level
        self.pending = {}
        self.pending_bytes = 0
        self.names = set()
        self.blocks = 0
        self.chain = bytes(32)
        self.bytes = 0
        self.closed = False
        self.poisoned = False
        self._write(MAGIC)

    def _write(self, data):
        self.poisoned = True
        if self.stream.write(data) != len(data):
            raise OSError('SHORT_BATCH_WRITE')
        self.stream.flush()
        if self.sync is not None:
            self.sync()
        self.bytes += len(data)
        self.poisoned = False

    def append(self, name, data):
        if (self.closed or self.poisoned or not _valid_name(name)
                or name in self.names or len(self.names) >= self.record_cap
                or type(data) is not bytes):
            raise ValueError('BATCH_WRITER_MEMBER_STATE')
        width = ENTRY.size + len(name) + len(data)
        if width > BLOCK_RAW:
            raise ValueError('BATCH_MEMBER_MAXIMUM')
        if self.pending_bytes + width > BLOCK_RAW or len(self.pending) == MAX_ROWS:
            self.flush()
        self.pending[name] = data
        self.names.add(name)
        self.pending_bytes += width

    def _emit(self, codec, payload, raw_size, count):
        header = HEADER.pack(codec, len(payload), raw_size, count)
        check = sha256(self.chain + header + payload).digest()
        self._write(header + payload + check)
        self.chain = check

    def flush(self):
        self._flush(self.live_cap)

    def _flush(self, cap):
        if self.closed or self.poisoned:
            raise ValueError('BATCH_WRITER_CLOSED_OR_POISONED')
        if not self.pending:
            return
        raw = b''.join(ENTRY.pack(len(name), len(data), sha256(data).digest()) +
                       name.encode('ascii') + data for name, data in self.pending.items())
        compressed = zlib.compress(raw, self.level)
        codec, payload = (2, compressed) if len(compressed) < len(raw) else (1, raw)
        if self.bytes + HEADER.size + len(payload) + 32 + SEALED_BYTES > cap:
            raise ValueError('BATCH_WORST_CASE_CAPACITY_EXHAUSTED')
        self._emit(codec, payload, len(raw), len(self.pending))
        self.blocks += 1
        self.pending.clear()
        self.pending_bytes = 0

    def close(self):
        self._flush(self.cap)
        self._emit(0, SEAL.pack(self.blocks, len(self.names)), 0, 0)
        self.closed = True
        return dict(bytes=self.bytes, blocks=self.blocks, members=len(self.names),
                    chain_sha256=self.chain.hex(), cumulative_open_debit=OPEN_DEBIT)
