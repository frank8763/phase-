"""Reconstruct exact query wires from their already committed logical inputs."""

from hashlib import sha256
from contextlib import contextmanager
import json
from pathlib import Path
import re
import struct

from experiments.manual_four_lane_batch.record_access import Records, open_audit, open_capture
from experiments.v2271_joined_initializer_recording_driver.metadata_pack import serialized


WIRE = re.compile(r'FILTER_QUERY_(\d{4,5})_WIRE\.json')
WIRE_REF = b'PHWIRE1\0'
ACK = struct.Struct('<I32s')
MAX_WIRE = 1024**2


def sequence(name):
    match = WIRE.fullmatch(name)
    if match is None:
        return None
    i = int(match[1])
    if i >= 11520 or match[1] != f'{i:04d}':
        raise ValueError('WIRE_REFERENCE_QUERY_DOMAIN')
    return i


def input_name(i):
    return f'FILTER_QUERY_{i:04d}_INPUT.json'


def wire_bytes(i, original):
    """The fixed FrameChannel serialization, including the trailing newline."""
    raw = json.dumps(json.loads(original), allow_nan=False).encode() + b'\n'
    if len(raw) > MAX_WIRE:
        raise ValueError('WIRE_REFERENCE_BYTE_LIMIT')
    return raw, dict(sequence=i, bytes=len(raw), sha256=sha256(raw).hexdigest())


def encode(name, raw, read):
    i = sequence(name)
    if i is None:
        return raw
    canonical, ack = wire_bytes(i, read(input_name(i)))
    if raw != serialized(dict(text=canonical.decode(), **ack)):
        raise ValueError('WIRE_REFERENCE_EXACT_PRODUCER_BYTES')
    return WIRE_REF + ACK.pack(ack['bytes'], bytes.fromhex(ack['sha256']))


def decode(name, raw, read):
    if not raw.startswith(WIRE_REF):
        return raw
    i = sequence(name)
    if i is None or len(raw) != len(WIRE_REF)+ACK.size:
        raise ValueError('WIRE_REFERENCE_SCHEMA')
    expected_length, expected_sha = ACK.unpack_from(raw, len(WIRE_REF))
    canonical, ack = wire_bytes(i, read(input_name(i)))
    if len(canonical) != expected_length or bytes.fromhex(ack['sha256']) != expected_sha:
        raise ValueError('WIRE_REFERENCE_RESTORED_ACK_CHANGED')
    return serialized(dict(text=canonical.decode(), **ack))


class WireRecords(Records):
    """Reader and writer for a new source that explicitly selects references."""

    def write_json(self, path, value):
        name = self._name(path)
        if self.writer is None or not name.endswith('.json'):
            raise ValueError('WIRE_REFERENCE_READ_ONLY_OR_FORMAT')
        def saved_input(member):
            # A direct reference can only point back to the same query input.
            if member not in self.writer.lookup.index:
                self.writer.flush()
            if member not in self.writer.lookup.index:
                raise ValueError('WIRE_REFERENCE_INPUT_NOT_COMMITTED')
            return self.writer.lookup.read(member)
        self.writer.append(name, encode(name, serialized(value), saved_input))

    def _raw(self, path):
        path = Path(path)
        original = super()._raw
        return decode(path.name, original(path), lambda n: original(path.with_name(n)))

    def verify_all(self, output):
        report = super().verify_all(output)
        for name in self.view.names('FILTER_QUERY_*_WIRE.json'):
            if not self.view.read(name).startswith(WIRE_REF):
                raise ValueError('WIRE_REFERENCE_EXPECTED_IN_SELECTED_LAYOUT')
            self._raw(self.output/name)
        return dict(report, all_wire_receipts_reconstructed=True)


@contextmanager
def capture(output, **options):
    with open_capture(output, **options) as store:
        yield WireRecords(store.output, None, fallback_json=store.fallback_json,
                          fallback_npz=store.fallback_npz, fallback_sha=store.fallback_sha,
                          writer=store.writer)


@contextmanager
def audit(output, **options):
    with open_audit(output, **options) as store:
        yield WireRecords(store.output, store.view, fallback_json=store.fallback_json,
                          fallback_npz=store.fallback_npz, fallback_sha=store.fallback_sha)
