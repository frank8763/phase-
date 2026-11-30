"""Lifetime of the explicitly selected new logical record stream.

Every emitted byte still passes the original output boundary and quota.
The seal is read independently before replay and scientific audit.
"""

from hashlib import sha256
import os

from experiments.manual_four_lane_batch.batch_records import OPEN_DEBIT, Reader
from experiments.manual_four_lane_batch.record_access import LiveWriter
from experiments.manual_four_lane_batch.wire_records import DepthWireRecords


class Session:
    def __init__(self, context, numpy, quota):
        if getattr(context, 'BATCH_ACCESS', None) is not None:
            raise ValueError('FRESH_BATCH_SESSION_REQUIRED')
        self.context, self.quota = context, quota
        self.output = quota.output
        self.path = self.output/'BATCH_RECORDS.bin'
        self.write_stream = self.read_stream = None
        self.sealed = False
        self.fallback_json, self.fallback_sha = context.read, context.sha
        try:
            self.write_stream = self.path.open('xb')
            self.read_stream = self.path.open('rb')
            # Keep the previous 75 MiB normal byte ceiling, including its
            # intercepted open. Console and setup retain their own charges.
            cap = 75*1024**2-OPEN_DEBIT
            writer = LiveWriter(self.write_stream, self.read_stream,
                                byte_cap=cap,
                                sync=lambda:os.fsync(self.read_stream.fileno()))
            self.options = dict(numpy=numpy, fallback_npz=numpy.load,
                                fallback_json=self.fallback_json,
                                fallback_sha=self.fallback_sha)
            self.access = DepthWireRecords(self.output, None, writer=writer,
                                           **self.options)
            context.BATCH_ACCESS = self.access
        except BaseException:
            self.close()
            raise

    def save(self, name, value, atomic):
        path = self.output/name
        if self.access.eligible(path):
            self.access.write_json(path, value)
            # Each decision remains durable before it can authorize a step.
            self.access.writer.flush()
            return None
        return self.quota.atomic(path, value, atomic)

    def seal(self):
        if self.sealed:
            raise ValueError('BATCH_SESSION_SEAL_ONCE')
        receipt = self.access.writer.close()
        self.write_stream.close()
        self.write_stream = None
        self.read_stream.seek(0)
        reader = Reader(self.read_stream, byte_cap=75*1024**2-OPEN_DEBIT)
        access = DepthWireRecords(self.output, reader, **self.options)
        proof = access.verify_all(self.output)
        if (proof['bytes'] != receipt['bytes']
                or proof['chain_sha256'] != receipt['chain_sha256']):
            raise ValueError('INDEPENDENT_BATCH_SEAL_CHANGED')
        self.access = self.context.BATCH_ACCESS = access
        self.sealed = True
        return dict(receipt, independent=proof,
                    file_sha256=sha256(self.path.read_bytes()).hexdigest())

    def close(self):
        # Never fabricate a seal on an I/O failure. Retain that partial file.
        if getattr(self.context, 'BATCH_ACCESS', None) is getattr(self, 'access', None):
            self.context.BATCH_ACCESS = None
        for stream in (self.write_stream, self.read_stream):
            if stream is not None and not stream.closed:
                stream.close()


def eligible(context, path):
    access = getattr(context, 'BATCH_ACCESS', None)
    return access is not None and access.eligible(path)
