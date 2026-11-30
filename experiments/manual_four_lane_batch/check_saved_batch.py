"""Zero-integration exercise on the immutable PSF failure corpus."""

from collections import Counter, defaultdict
from hashlib import sha256
import io
import json
from pathlib import Path
import re

from experiments.manual_four_lane.navigation import MAX_QUERIES
from experiments.manual_four_lane.owner_budget import OWNER_HOLD
from experiments.manual_four_lane_batch.batch_records import (
    BLOCK_RAW, ENTRY, HEADER, MAGIC, OPEN_DEBIT, SEALED_BYTES, Reader, Writer,
)
from experiments.v2271_joined_initializer_recording_driver import metadata_pack
from experiments.v2302_integrated_psf_capability.capacity import NORMAL_POOL


CAP = NORMAL_POOL - OWNER_HOLD
CORPUS = (Path(__file__).resolve().parents[2] /
          'runs/manual_four_lane_production_wire/assignments/PSF/common_01/actual')
FAMILY = re.compile(r'(FILTER_QUERY_|cycle_|SCCR_UNION_PRIVATE_|SCCR_UNION_|'
                    r'SCCR_CP_COMMIT_|SCCR_CP_\w+_|SCCR_DEPTH_)(\d+)_(.*)')
SENSOR = re.compile(r'(SCCR_UNION_PRIVATE_|SCCR_UNION_|SCCR_CP_COMMIT_|SCCR_DEPTH_)'
                    r'(\d{6})\.(json|npz)')


def load():
    groups = defaultdict(dict)
    missing = []
    for name in metadata_pack.index(CORPUS):
        path = CORPUS/name
        if not path.is_file():
            missing.append(name)
            continue
        match = FAMILY.fullmatch(name)
        prefix, token, _ = match.groups()
        groups[int(token) if prefix == 'FILTER_QUERY_' else int(token)//5][name] = (
            metadata_pack.read_bytes(path))
    for path in sorted(CORPUS.iterdir()):
        match = SENSOR.fullmatch(path.name)
        if match:
            assert path.is_file() and not path.is_symlink()
            groups[int(match[2])//5][path.name] = path.read_bytes()
    return groups, missing


def verify_rejections(raw):
    for value in (raw[:-1], raw + b'x', raw[:25] + bytes([raw[25] ^ 1]) + raw[26:]):
        try:
            Reader(io.BytesIO(value), byte_cap=CAP)
        except ValueError:
            continue
        raise AssertionError('BATCH_ACCEPTED_DAMAGED_STREAM')

    with io.BytesIO() as stream:
        writer = Writer(stream, byte_cap=128)
        writer.append('blocked.json', sha256(b'record').digest() * 100)
        before = writer.bytes
        try:
            writer.flush()
        except ValueError as e:
            assert str(e) == 'BATCH_WORST_CASE_CAPACITY_EXHAUSTED'
        else:
            raise AssertionError('BATCH_CROSSED_BYTE_CAP')
        assert writer.bytes == before and stream.tell() == before

    with io.BytesIO() as stream:
        cap = len(MAGIC) + SEALED_BYTES + HEADER.size + BLOCK_RAW + 32
        writer = Writer(stream, byte_cap=cap, reserve_final_batch=True)
        data = b'saved already-produced evidence'
        writer.append('retained.json', data)
        try:
            writer.flush()
        except ValueError as e:
            assert str(e) == 'BATCH_WORST_CASE_CAPACITY_EXHAUSTED'
        else:
            raise AssertionError('BATCH_USED_FINAL_RESERVE_DURING_NORMAL_WRITE')
        writer.close()
        stream.seek(0)
        assert Reader(stream, byte_cap=cap).read('retained.json') == data


def run():
    groups, missing = load()
    reference = {}
    costs = []
    raw_costs = []
    with io.BytesIO() as stream:
        writer = Writer(stream, byte_cap=CAP - OPEN_DEBIT, reserve_final_batch=True)
        for _, records in sorted(groups.items()):
            before = writer.bytes
            for name, data in sorted(records.items()):
                assert name not in reference
                writer.append(name, data)
                reference[name] = data
            writer.flush()
            costs.append(writer.bytes - before)
            raw_costs.append(HEADER.size+32+sum(ENTRY.size+len(n)+len(b)
                                                for n, b in records.items()))
        receipt = writer.close()
        raw = stream.getvalue()
        stream.seek(0)
        reader = Reader(stream, byte_cap=CAP)
        assert reader.bytes == receipt['bytes'] and reader.chain.hex() == receipt['chain_sha256']
        assert reader.names() == sorted(reference)
        for _, records in sorted(groups.items()):
            for name, original in records.items():
                assert reader.read(name) == original
    verify_rejections(raw)
    assert len(costs) == 168
    registered_at_observed_max = len(MAGIC) + SEALED_BYTES + OPEN_DEBIT + max(costs)*MAX_QUERIES
    observed = dict(receipt, cap_bytes=CAP, byte_equal_members=len(reference),
                    actual_member_bytes=sum(map(len, reference.values())),
                    archive_sha256=sha256(raw).hexdigest(), uncommitted_old_records=missing,
                    cycle_batches=len(costs), largest_encoded_batch=max(costs),
                    largest_raw_batch=max(raw_costs),
                    floor_from_actual_paths=Counter(
                        'JSON' if name.endswith('.json') else 'NPZ' for name in reference),
                    truncated_modified_trailing_and_oversize_rejected=True,
                    pending_evidence_retained_using_separate_final_reserve=True)
    return dict(scope='SAVED_PSF_REAL_RECORD_BATCH_ROUNDTRIP', observed=observed,
                registered_queries=MAX_QUERIES, observed_max_scaled_bytes=registered_at_observed_max,
                observed_mean_scaled_bytes=(sum(costs)*MAX_QUERIES+len(costs)-1)//len(costs),
                available_other_io_bytes=CAP, full_case_qualified=False,
                model_native=0, numerical_replay_native=0, scientific_audit=False)


def stress():
    from experiments.v2334_four_lane_io.console import HOLD_BYTES

    class CounterStream:
        def __init__(self):
            self.bytes = 0
            self.digest = sha256()

        def write(self, value):
            self.bytes += len(value)
            self.digest.update(value)
            return len(value)

        def flush(self):
            pass

    by_tick, _ = load()
    groups = list(by_tick.values())
    stream = CounterStream()
    writer = Writer(stream, byte_cap=CAP-OPEN_DEBIT, reserve_final_batch=True)
    for i in range(MAX_QUERIES):
        for name, body in sorted(groups[i % len(groups)].items()):
            writer.append(f'{i:05}_{name}', body)
        try:
            writer.flush()
        except ValueError as e:
            assert str(e) == 'BATCH_WORST_CASE_CAPACITY_EXHAUSTED'
            break
    else:
        raise AssertionError('REGISTERED_STRESS_LIMIT_EXPECTED_NEGATIVE')
    receipt = writer.close()
    assert receipt['blocks'] == i+1 and receipt['bytes'] == stream.bytes
    assert receipt['bytes'] + OPEN_DEBIT <= CAP
    return dict(scope='REUSED_REAL_CAPTURE_CAPACITY_STRESS_ONLY', registered_cycles=MAX_QUERIES,
                complete_normal_batches=i, first_refused_batch=i+1, sealed_bytes=stream.bytes,
                reserve_retained_last_already_buffered_batch=True,
                sha256=stream.digest.hexdigest(), transport_bytes_on_disk=0,
                original_console_cold_hold_bytes=HOLD_BYTES, other_io_cap_after_owner_bytes=CAP,
                work_per_normal_cycle=4415, registered_python_native_work=4415*MAX_QUERIES,
                original_python_native_cap=25000000, optimizer_calls=0, vehicle_native=0)


if __name__ == '__main__':
    import sys

    checks = {(): run, ('--stress',): stress}
    print(json.dumps(checks[tuple(sys.argv[1:])](), sort_keys=True))
