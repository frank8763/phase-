"""Measure exact redundancy in the retained PSF query corpus without a new codec."""

from collections import Counter
import json
import zlib

from experiments.manual_four_lane.navigation import MAX_QUERIES
from experiments.manual_four_lane_batch.check_saved_batch import CAP, load
from experiments.manual_four_lane_batch.depth_capacity import decode_frame, encode_frame
from experiments.manual_four_lane_batch.wire_records import decode, encode


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


def measure(np):
    groups, missing = load()
    original = {name: raw for group in groups.values() for name, raw in group.items()}
    values = {}
    frequency = Counter()
    for name, raw in original.items():
        if name.endswith('.json') and not name.endswith('_WIRE.json'):
            value = json.loads(raw)
            if compact(value) + b'\n' != raw:
                raise ValueError('CORPUS_JSON_SERIALIZATION_CHANGED')
            values[name] = value
            count_large_values(value, frequency)

    index = {}
    table = []
    factored_groups = []
    depth_bytes = 0
    unfactored_bytes = 0
    for _, records in sorted(groups.items()):
        before, after = [], []
        for name, raw in sorted(records.items()):
            if name.endswith('.npz'):
                stored = encode_frame(np, name, raw, original.__getitem__)
                if decode_frame(np, name, stored, original.__getitem__) != raw:
                    raise ValueError('CORPUS_DEPTH_ROUNDTRIP')
                depth_bytes += len(stored)
            elif name.endswith('_WIRE.json'):
                stored = encode(name, raw, original.__getitem__)
                if decode(name, stored, original.__getitem__) != raw:
                    raise ValueError('CORPUS_WIRE_ROUNDTRIP')
                before.append(stored)
                after.append(stored)
            else:
                factored = compact(replace(values[name], frequency, index, table))
                if compact(restore(json.loads(factored), table)) + b'\n' != raw:
                    raise ValueError('CORPUS_FACTORED_JSON_ROUNDTRIP')
                before.append(raw)
                after.append(factored)
        unfactored_bytes += len(zlib.compress(b'\n'.join(before), 6))
        factored_groups.append(b'\n'.join(after))

    dictionary_bytes = sum(len(zlib.compress(item, 6)) for item in table)
    by_query_bytes = sum(len(zlib.compress(group, 6)) for group in factored_groups)
    contiguous_bytes = len(zlib.compress(b'\n'.join(factored_groups) + b'\n', 6))
    base_bytes = dictionary_bytes + depth_bytes
    def scale(size):
        return (size*MAX_QUERIES + len(groups)-1)//len(groups)
    return dict(queries=len(groups), exact_restored_records=len(original),
                old_incomplete_records=len(missing), depth_bytes=depth_bytes,
                unfactored_json_bytes=unfactored_bytes, dictionary_members=len(table),
                dictionary_bytes=dictionary_bytes, factored_json_query_bytes=by_query_bytes,
                factored_json_contiguous_bytes=contiguous_bytes,
                factored_query_observed_scale_bytes=scale(by_query_bytes+base_bytes),
                factored_contiguous_observed_scale_bytes=scale(contiguous_bytes+base_bytes),
                current_normal_batch_hold_bytes=CAP, offline_two_pass_sample_only=True,
                formal_capacity_qualified=False)


def count_large_values(value, frequency):
    if type(value) not in (dict, list):
        return
    raw = compact(value)
    if len(raw) >= 96:
        frequency[raw] += 1
    for child in value.values() if type(value) is dict else value:
        count_large_values(child, frequency)


def replace(value, frequency, index, table):
    if type(value) not in (dict, list):
        return value
    raw = compact(value)
    if len(raw) >= 96 and frequency[raw] > 1:
        if raw not in index:
            index[raw] = len(table)
            table.append(raw)
        return {'$phase_benchmark_ref': index[raw]}
    if type(value) is list:
        return [replace(child, frequency, index, table) for child in value]
    if '$phase_benchmark_ref' in value:
        raise ValueError('CORPUS_RESERVED_FIELD')
    return {name: replace(child, frequency, index, table) for name, child in value.items()}


def restore(value, table):
    if type(value) is list:
        return [restore(child, table) for child in value]
    if type(value) is dict:
        if '$phase_benchmark_ref' in value:
            return json.loads(table[value['$phase_benchmark_ref']])
        return {name: restore(child, table) for name, child in value.items()}
    return value
