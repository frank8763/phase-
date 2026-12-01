"""Read a filter's actual fixed-stop request from its sealed batch recording."""

from hashlib import sha256
import json
import struct
from pathlib import Path

from experiments.manual_four_lane.method_artifacts import verify_shared_frame
from experiments.manual_four_lane_batch.batch_records import OPEN_DEBIT, Reader
from experiments.manual_four_lane.source_snapshot import load_snapshot


ROOT = Path(__file__).resolve().parents[2]
CAPTURE_BYTES = 75 * 1024**2 - OPEN_DEBIT
SNAPSHOT = 'FROZEN_SOURCE_INPUTS.json.gz'
REQUEST = 'FILTER_QUERY_0000_INPUT.json'


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load_fixed_stop_frame(source, method, *, snapshot, recovery):
    """Validate the exact preserved input to a future no-plant peer query."""
    if method not in {'PSF', 'PCBF'} or snapshot['capture_layout'] != 'PHREC1_BATCH':
        raise ValueError('BATCH_ONLINE_REGISTERED_FILTER_REQUIRED')
    if (not source.is_relative_to(ROOT/'runs') or source.resolve() != source
            or recovery['snapshot_sha256'] != digest(source/SNAPSHOT)
            or recovery['every_actual_remote_block_member_whole_index_SHA'] is not True):
        raise ValueError('BATCH_ONLINE_SOURCE_RECOVERY_REQUIRED')
    publication = read(source/'RESULT_REMOTE_CLOSURE.json')
    published_results = read(source/'ROUND_RESULT.json')['outcomes']
    if (publication['snapshot_sha256'] != recovery['snapshot_sha256']
            or not publication['release_id']
            or publication['all_actual_Git_block_member_whole_index_SHA'] is not True):
        raise ValueError('BATCH_ONLINE_FIXED_STOP_REMOTE_CLOSURE_REQUIRED')
    lane = source/'qualification'/method
    once, closed = (read(lane/name) for name in ('ONCE.json', 'COMPLETION.json'))
    result_path = lane/'actual/RESULT.json'
    if (once['method'] != method or once['attempts'] != 1
            or once['snapshot_sha256'] != recovery['snapshot_sha256']
            or closed['method'] != method or closed['closed'] is not True
            or closed['passed'] is not True or closed['result_sha256'] != digest(result_path)
            or closed['result_sha256'] != published_results[method]['sha256']):
        raise ValueError('BATCH_ONLINE_FIXED_STOP_OWNER_OR_RESULT')
    result = read(result_path)
    audit = result['independent_audit']
    if (result['recording_qualification_passed'] is not True
            or result['new_actual_native'] != 2200 or result['own_replay_native'] != 2200
            or result['replay']['passed'] is not True or audit['passed'] is not True):
        raise ValueError('BATCH_ONLINE_FIXED_STOP_REPLAY_OR_AUDIT')
    frames = audit['shared_sensor_audit']['frames']
    if (len(frames) != 1 or frames[0]['native'] != 0 or frames[0]['passed'] is not True
            or frames[0]['complete186_arithmetic_byte_exact'] is not True):
        raise ValueError('BATCH_ONLINE_INDEPENDENT_ORIGIN_FRAME_REQUIRED')

    receipt = result['batch_records']
    stream_path = lane/'actual/BATCH_RECORDS.bin'
    capture_bytes=CAPTURE_BYTES
    if snapshot.get('complete_record_capacity') is True:
        from experiments.manual_four_lane_batch.production_capacity import bound
        capture_bytes=bound()['items']['batch_record_bytes']-OPEN_DEBIT
    if (stream_path.resolve() != stream_path or stream_path.stat().st_size != receipt['bytes']
            or not 0 < receipt['bytes'] <= capture_bytes
            or digest(stream_path) != receipt['file_sha256']):
        raise ValueError('BATCH_ONLINE_SEALED_STREAM_IDENTITY')
    if (lane/'actual'/REQUEST).exists() or (lane/'actual'/REQUEST).is_symlink():
        raise ValueError('BATCH_ONLINE_DUPLICATE_REQUEST_PATH')
    with stream_path.open('rb') as stream:
        reader = Reader(stream, byte_cap=capture_bytes)
        if (reader.chain.hex() != receipt['chain_sha256'] or reader.blocks != receipt['blocks']
                or len(reader.index) != receipt['members']):
            raise ValueError('BATCH_ONLINE_SEAL_OR_MEMBER_COUNT')
        if snapshot.get('complete_record_capacity') is True:
            from experiments.manual_four_lane_batch.compact_paths import CompactPaths
            import numpy
            view=CompactPaths(lane/'actual',reader,numpy=numpy,
                fallback_json=read,fallback_npz=numpy.load,fallback_sha=digest)
            raw=view._raw(lane/'actual'/REQUEST)
            origin=view.read_json(lane/'actual/cycle_000000_origin.json')
            recorded=view.read_json(lane/'actual/SCCR_UNION_000000.json')
        else:
            raw = reader.read(REQUEST)
            origin = json.loads(reader.read('cycle_000000_origin.json'))
            recorded = json.loads(reader.read('SCCR_UNION_000000.json'))

    frame = json.loads(raw)
    shared = verify_shared_frame(frame, snapshot['files'])
    if (frame['current']['method'] != method or shared['native_tick'] != 0
            or shared['measured_packet'] != origin['receipt']['packet']
            or shared['sensor_packet_sha256'] != recorded['sensor_packet_sha256']
            or bytes.fromhex(shared['complete186_f32_le_hex'])
            != struct.pack('<186f', *recorded['observation186'])):
        raise ValueError('BATCH_ONLINE_REQUEST_MUST_MATCH_AUDITED_ORIGIN')
    return frame, dict(request_bytes=len(raw), request_sha256=sha256(raw).hexdigest(),
                       result_sha256=closed['result_sha256'], batch_sha256=receipt['file_sha256'],
                       snapshot_sha256=recovery['snapshot_sha256'], result_release=publication['release_id'])


def check_saved(source, methods):
    snapshot = load_snapshot(source/SNAPSHOT)
    recovery = read(source/'ACTUAL_INPUT_RECOVERY.json')
    original = ROOT/'runs/manual_online_peer_source'
    old_auth = read(original/'QUALIFICATION_AUTHORIZATION.json')
    checks = {}
    for method in methods:
        frame, binding = load_fixed_stop_frame(source, method, snapshot=snapshot, recovery=recovery)
        old_path = original/'qualification'/method/'actual/RESULT.json'
        old_result = read(old_path)
        old_closed = read(old_path.parents[1]/'COMPLETION.json')
        if (old_closed['passed'] is not True or old_closed['sha256'] != digest(old_path)
                or old_result['method'] != method or old_result['new_physical_steps'] != 0
                or old_result['closed']['optimizer_calls'] != 1):
            raise ValueError('ARCHIVED_PEER_COMPARATOR_IDENTITY')
        reference = read(ROOT/old_auth['inputs'][method])
        checks[method] = dict(binding,
            actual_186_bytes=len(bytes.fromhex(frame['current']['shared_information']['complete186_f32_le_hex'])),
            case_equal=frame['request']['case'] == reference['request']['case'],
            public_known_equal=frame['request']['public_known'] == reference['request']['public_known'],
            old_online_result_sha256=old_closed['sha256'],
            old_online_snapshot_sha256=old_result['actual_recovery']['snapshot_sha256'],
            exact_same_source=old_result['actual_recovery']['snapshot_sha256'] == recovery['snapshot_sha256'])
    return checks


def origin_inputs(source, method):
    if (method not in {'PSF', 'PCBF'} or not source.is_relative_to(ROOT/'runs')
            or source.resolve() != source):
        raise ValueError('BATCH_ONLINE_CANONICAL_ORIGIN_REQUIRED')
    owner = source/'qualification'/method
    paths = [source/name for name in (SNAPSHOT, 'ACTUAL_INPUT_RECOVERY.json',
             'RESULT_REMOTE_CLOSURE.json', 'ROUND_RESULT.json')]
    paths.extend(owner/name for name in ('ONCE.json', 'COMPLETION.json',
                 'actual/BATCH_RECORDS.bin', 'actual/RESULT.json'))
    if any(path.resolve() != path or not path.is_file() for path in paths):
        raise ValueError('BATCH_ONLINE_REGULAR_ORIGIN_FILES_REQUIRED')
    return paths
