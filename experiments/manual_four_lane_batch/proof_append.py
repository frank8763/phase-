"""Keep the canonical prediction format and replace its repeated opens."""

import os
from pathlib import Path

from experiments.v1903_dwa_durable_proof_pack.proof_pack import blob


class ProofAppender:
    def __init__(self, path, quota, *, byte_cap, opener=None):
        self.path = Path(path).absolute()
        if (self.path.parent != quota.output or self.path.name != 'DWA_PREDICTIONS.pack'
                or self.path.exists() or self.path.is_symlink() or byte_cap <= 8192):
            raise ValueError('PREDICTION_APPEND_SCOPE_OR_CAP')
        self.quota = quota
        self.payload_cap = byte_cap - 8192
        self.opener = (lambda path: path.open('xb')) if opener is None else opener
        self.offset = 0
        self.attempted = set()
        self.stream = None
        self.poisoned = self.closed = False

    def append(self, name, raw):
        if self.poisoned or self.closed or name in self.attempted:
            raise ValueError('PREDICTION_APPEND_CLOSED_OR_DUPLICATE')
        self.poisoned = True
        self.attempted.add(name)
        frame = blob(name, raw)
        if self.offset + len(frame) > self.payload_cap:
            raise ValueError('PREDICTION_APPEND_CAPACITY')
        self.quota.admit(len(frame) + (8192 if self.stream is None else 0),
                         'BOUNDED_CANONICAL_PROOF_APPEND')
        if self.stream is None:
            self.stream = self.opener(self.path)
        if self.stream.write(frame) != len(frame):
            raise OSError('PREDICTION_APPEND_SHORT_WRITE')
        self.stream.flush()
        with self.path.open('rb') as readback:
            os.fsync(readback.fileno())
        receipt = dict(name=name, offset=self.offset, frame_bytes=len(frame), committed=True)
        self.offset += len(frame)
        self.poisoned = False
        return receipt

    def close(self):
        if self.closed:
            raise ValueError('PREDICTION_APPEND_ALREADY_CLOSED')
        self.closed = True
        if self.stream is not None:
            self.stream.close()
