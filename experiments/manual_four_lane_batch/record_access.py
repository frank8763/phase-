"""Scoped metadata and depth access for a future source-bound driver.

The caller supplies the original intercepted writer. Existing files outside
the explicit record families retain their original storage and read path.
"""

import fnmatch
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
from contextlib import contextmanager

from experiments.manual_four_lane_batch.batch_records import (
    HEADER, OPEN_DEBIT, Block, BlockLookup, Reader, Writer,
)
from experiments.v2271_joined_initializer_recording_driver.metadata_pack import (
    serialized,
)


FAMILIES = re.compile(
    r'(?:cycle_\d{6}_[A-Za-z0-9_]+|FILTER_QUERY_\d{4,5}_[A-Za-z0-9_]+|'
    r'SCCR_UNION_(?:PRIVATE_)?\d{6}|SCCR_CP_(?:COMMIT_\d{6}|\d{6}_PROPOSAL)|'
    r'SCCR_DEPTH_\d{6})\.json|SCCR_DEPTH_\d{6}\.npz'
)


class ArrayAccess:
    def __init__(self, numpy, read):
        self._numpy = numpy
        self.load = read

    def __getattr__(self, name):
        return getattr(self._numpy, name)


class LiveWriter(Writer):
    """Index blocks only after the intercepted stream write and sync succeed."""

    def __init__(self, stream, read_stream, *, byte_cap, sync):
        self.lookup = BlockLookup(read_stream)
        super().__init__(stream, byte_cap=byte_cap, reserve_final_batch=True, sync=sync)

    def _emit(self, codec, payload, raw_size, count):
        offset = self.bytes + HEADER.size
        super()._emit(codec, payload, raw_size, count)
        if codec:
            block = Block(offset, len(payload), raw_size, codec, sha256(payload).digest())
            self.lookup.index.update((name, block) for name in self.pending)

    def read_record(self, name):
        if self.poisoned:
            raise ValueError('BATCH_WRITER_POISONED')
        if name in self.pending:
            return self.pending[name]
        return self.lookup.read(name)


class Records:
    def __init__(self, output, stream, *, fallback_json, fallback_npz,
                 fallback_sha, writer=None):
        self.output = Path(output).absolute()
        self.view = stream
        self.writer = writer
        self.fallback_json = fallback_json
        self.fallback_npz = fallback_npz
        self.fallback_sha = fallback_sha

    def eligible(self, path):
        path = Path(path).absolute()
        return path.parent == self.output and FAMILIES.fullmatch(path.name) is not None

    def _name(self, path):
        path = Path(path).absolute()
        if not self.eligible(path) or path.exists() or path.is_symlink():
            raise ValueError('BATCH_RECORD_SCOPE_OR_DUPLICATE_PHYSICAL_INODE')
        return path.name

    def write_json(self, path, value):
        name = self._name(path)
        if self.writer is None or not name.endswith('.json'):
            raise ValueError('BATCH_RECORD_READ_ONLY_OR_FORMAT')
        self.writer.append(name, serialized(value))

    def write_depth(self, path, arrays, np):
        name = self._name(path)
        if self.writer is None or not name.endswith('.npz') or set(arrays) != {'depth'}:
            raise ValueError('BATCH_RECORD_DEPTH_SCHEMA')
        depth = np.asarray(arrays['depth'])
        if depth.shape != (64, 64) or depth.dtype.str != '<f4' or not np.isfinite(depth).all():
            raise ValueError('BATCH_RECORD_DEPTH_SHAPE')
        with io.BytesIO() as data:
            np.savez_compressed(data, depth=depth)
            self.writer.append(name, data.getvalue())

    def _raw(self, path):
        name = self._name(path)
        if self.writer is not None:
            return self.writer.read_record(name)
        return self.view.read(name)

    def read_json(self, path):
        if not self.eligible(path):
            return self.fallback_json(path)
        return json.loads(self._raw(path))

    def load_npz(self, path, *args, **kwargs):
        if not self.eligible(path):
            return self.fallback_npz(path, *args, **kwargs)
        if args or (kwargs and kwargs != {'allow_pickle': False}):
            raise ValueError('BATCH_RECORD_NPZ_OPTIONS')
        return self.fallback_npz(io.BytesIO(self._raw(path)), allow_pickle=False)

    def sha(self, path):
        if not self.eligible(path):
            return self.fallback_sha(path)
        return sha256(self._raw(path)).hexdigest()

    def exists(self, path):
        if not self.eligible(path):
            return Path(path).exists()
        name = self._name(path)
        if self.writer is not None:
            return name in self.writer.names
        return name in self.view.index

    def glob(self, pattern):
        names = self.writer.names if self.writer is not None else self.view.index
        logical = {self.output/name for name in names if fnmatch.fnmatchcase(name, pattern)}
        physical = set(self.output.glob(pattern))
        if any(self.eligible(path) for path in physical):
            raise ValueError('BATCH_RECORD_DUPLICATE_PHYSICAL_LIST')
        return iter(sorted(logical | physical))

    def verify_all(self, output):
        if Path(output).absolute() != self.output or self.writer is not None:
            raise ValueError('BATCH_INDEPENDENT_SEALED_STREAM_REQUIRED')
        for name in self.view.names():
            self._name(self.output/name)
            self.view.read(name)
        return dict(records=len(self.view.index), bytes=self.view.bytes,
                    blocks=self.view.blocks, chain_sha256=self.view.chain.hex(),
                    all_raw_bytes_SHA_verified=True)

    def source_globals(self, numpy=None):
        """Supply exact payload primitives to a separately registered source body."""
        values = dict(records=self, read=self.read_json, sha=self.sha)
        if numpy is not None:
            values['np'] = ArrayAccess(numpy, self.load_npz)
        return values


@contextmanager
def open_capture(output, *, byte_cap, fallback_json, fallback_npz, fallback_sha):
    """Use the upstream charged output boundary and an independent read fd."""
    output = Path(output).absolute()
    path = output/'BATCH_RECORDS.bin'
    if not output.is_dir() or output.resolve() != output:
        raise ValueError('BATCH_OUTPUT_DIRECTORY')
    with path.open('xb') as writable, path.open('rb') as readable:
        writer = LiveWriter(writable, readable, byte_cap=byte_cap-OPEN_DEBIT,
                            sync=lambda: os.fsync(readable.fileno()))
        yield Records(output, None, writer=writer, fallback_json=fallback_json,
                      fallback_npz=fallback_npz, fallback_sha=fallback_sha)


@contextmanager
def open_audit(output, *, byte_cap, fallback_json, fallback_npz, fallback_sha):
    """Verify the sealed archive separately from the producer's index."""
    output = Path(output).absolute()
    path = output/'BATCH_RECORDS.bin'
    if output.resolve() != output or path.is_symlink() or not path.is_file():
        raise ValueError('BATCH_AUDIT_EXACT_RECORD_PATH')
    with path.open('rb') as stream:
        view = Reader(stream, byte_cap=byte_cap-OPEN_DEBIT)
        yield Records(output, view, fallback_json=fallback_json,
                      fallback_npz=fallback_npz, fallback_sha=fallback_sha)
