"""Lifetime of the explicitly selected new logical record stream.

Every emitted byte still passes the original output boundary and quota.
The seal is read independently before replay and scientific audit.
"""

from hashlib import sha256
import json
import os

from experiments.manual_four_lane_batch.batch_records import OPEN_DEBIT, Reader
from experiments.manual_four_lane_batch.record_access import LiveWriter
from experiments.manual_four_lane_batch.progress_records import ProgressRecords, SCHEMAS
from experiments.manual_four_lane_batch.wire_records import DepthWireRecords


def file_sha256(path):
    digest = sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024**2), b''):
            digest.update(block)
    return digest.hexdigest()


class Session:
    def __init__(self, context, numpy, quota, *, append_progress=False, compact_paths=False):
        if getattr(context, 'BATCH_ACCESS', None) is not None:
            raise ValueError('FRESH_BATCH_SESSION_REQUIRED')
        self.context, self.quota = context, quota
        self.output = quota.output
        self.path = self.output/'BATCH_RECORDS.bin'
        self.write_stream = self.read_stream = None
        self.sealed = False
        self.progress_path = self.output/'PROGRESS_RECORDS.bin'
        self.progress_write = self.progress_read = self.progress = None
        self.progress_latest = {}
        self.progress_atomic = None
        self.fallback_json, self.fallback_sha = context.read, context.sha
        self.byte_cap = 75*1024**2-OPEN_DEBIT
        self.record_class = DepthWireRecords
        if compact_paths:
            from experiments.manual_four_lane_batch.compact_paths import CompactPaths
            from experiments.manual_four_lane_batch.production_capacity import bound
            self.byte_cap = bound()['items']['batch_record_bytes']-OPEN_DEBIT
            self.record_class = CompactPaths
        try:
            self.write_stream = self.path.open('xb')
            self.read_stream = self.path.open('rb')
            # Keep the previous 75 MiB normal byte ceiling, including its
            # intercepted open. Console and setup retain their own charges.
            cap = self.byte_cap
            writer = LiveWriter(self.write_stream, self.read_stream,
                                byte_cap=cap,
                                sync=lambda:os.fsync(self.read_stream.fileno()))
            self.options = dict(numpy=numpy, fallback_npz=numpy.load,
                                fallback_json=self.fallback_json,
                                fallback_sha=self.fallback_sha)
            self.access = self.record_class(self.output, None, writer=writer,
                                           **self.options)
            if append_progress:
                self.progress_write = self.progress_path.open('xb')
                self.progress_read = self.progress_path.open('rb')
                self.progress = ProgressRecords(self.progress_write,
                    sync=lambda:os.fsync(self.progress_read.fileno()))
                if getattr(context, 'PROGRESS_ACCESS', None) is not None:
                    raise ValueError('FRESH_PROGRESS_SESSION_REQUIRED')
                context.PROGRESS_ACCESS = self
            context.BATCH_ACCESS = self.access
        except BaseException:
            self.close()
            raise

    def save(self, name, value, atomic):
        path = self.output/name
        if self.progress is not None and name in SCHEMAS:
            if self.sealed or path.exists() or path.is_symlink():
                raise ValueError('PROGRESS_ALIAS_ALREADY_PRESENT_OR_SEALED')
            self.progress_latest[name] = self.progress.append(name, value)
            self.progress_atomic = atomic
            return None
        if self.access.eligible(path):
            self.access.write_json(path, value)
            # Each decision remains durable before it can authorize a step.
            self.access.writer.flush()
            return None
        return self.quota.atomic(path, value, atomic)

    def latest_progress(self, path):
        if path.parent == self.output:
            return self.progress_latest.get(path.name)
        return None

    def seal(self):
        if self.sealed:
            raise ValueError('BATCH_SESSION_SEAL_ONCE')
        receipt = self.access.writer.close()
        self.write_stream.close()
        self.write_stream = None
        self.read_stream.seek(0)
        reader = Reader(self.read_stream, byte_cap=self.byte_cap)
        access = self.record_class(self.output, reader, **self.options)
        proof = access.verify_all(self.output)
        if (proof['bytes'] != receipt['bytes']
                or proof['chain_sha256'] != receipt['chain_sha256']):
            raise ValueError('INDEPENDENT_BATCH_SEAL_CHANGED')
        self.access = self.context.BATCH_ACCESS = access
        self.sealed = True
        result = dict(receipt, independent=proof, file_sha256=file_sha256(self.path))
        if self.progress is not None:
            stamp = self.progress.close()
            self.progress_write.close()
            self.progress_write = None
            view = self.progress.verify(self.progress_read, stamp)
            for name, raw in self.progress_latest.items():
                if view.read(self.progress.latest_name(name)) != raw:
                    raise ValueError('PROGRESS_LATEST_INDEPENDENT_READBACK')
                path = self.output/name
                self.quota.atomic(path, json.loads(raw), self.progress_atomic)
                if path.read_bytes() != raw:
                    raise ValueError('PROGRESS_COMPATIBILITY_VIEW_BYTES_CHANGED')
            result['progress'] = dict(stamp, counts=self.progress.counts.copy(),
                file_sha256=sha256(self.progress_path.read_bytes()).hexdigest(),
                independent_history_and_latest_verified=True)
        return result

    def close(self):
        # Never fabricate a seal on an I/O failure. Retain that partial file.
        if getattr(self.context, 'BATCH_ACCESS', None) is getattr(self, 'access', None):
            self.context.BATCH_ACCESS = None
        if getattr(self.context, 'PROGRESS_ACCESS', None) is self:
            self.context.PROGRESS_ACCESS = None
        for stream in (self.write_stream, self.read_stream, self.progress_write, self.progress_read):
            if stream is not None and not stream.closed:
                stream.close()


def eligible(context, path):
    access = getattr(context, 'BATCH_ACCESS', None)
    return access is not None and access.eligible(path)
