"""Verify the closed assignment against its raw record and archive receipts."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from experiments.manual_dec01_memory import night
from experiments.manual_dec02_monitor.checkpoint import owned
from experiments.manual_four_lane_batch.batch_records import Reader


def stream_sha(path):
    with path.open('rb') as stream:
        digest = sha256()
        for block in iter(lambda: stream.read(1024**2), b""):
            digest.update(block)
        return digest.hexdigest()


def recorded(actual, result):
    """Confirm the sealed batches and their numerical and independent evidence."""
    def check_batch(filename, data):
        path = actual/filename
        assert path.stat().st_size == data['bytes']
        assert stream_sha(path) == data['file_sha256']
        with path.open('rb') as stream:
            records = Reader(stream, byte_cap=data['bytes'])
            assert (records.blocks, len(records.index), records.chain.hex()) == (
                data['blocks'], data['members'], data['chain_sha256'])
        return data['members']

    total = result['new_actual_native']
    physical = result['physical']
    packed = physical['packed_physical']
    state = night.read(actual/'INDEPENDENT_FULL_STATE_BYTE_AUDIT.json')
    assert total == state['native'] == packed['native'] == physical['fully_recorded_native']
    assert state['independent_fullstate_bytes_verified'] and packed['canonical_complete']
    assert state['physical_chain_sha256'] == packed['chain_sha256']
    assert state['initial_fields'] == packed['initial_field_sha256']
    assert state['trace_fields'] == packed['original_trace_field_sha256']
    assert (actual/'PHYSICAL_RECORDS.blocks').stat().st_size == packed['bytes']
    assert result['canonical_nplus1_complete'] and result['fully_recorded_native'] == total

    batch = result['batch_records']
    members = check_batch('BATCH_RECORDS.bin', batch)
    progress = check_batch('PROGRESS_RECORDS.bin', batch['progress'])
    assert batch['independent']['all_raw_bytes_SHA_verified']
    assert batch['progress']['independent_history_and_latest_verified']
    replay = result['replay']
    assert night.read(actual/'physics/REPLAY.json') == replay
    assert replay['replay_native'] == result['own_replay_native'] == total
    assert replay['passed'] and replay['maximum_qpos_qvel_ctrl_mocap_error'] <= 1e-8
    assert replay['contact_mismatched_ticks'] == 0

    audit = result['independent_audit']
    saved = night.read(actual/'FINAL_INDEPENDENT_AUDIT.json')
    assert all(key in audit and audit[key] == expected for key, expected in saved.items())
    assert saved['actual_native'] == saved['own_replay_native'] == total
    assert audit['passed'] and saved['passed']
    return dict(native=total, n_plus_one_states=total+1, batch_members=members,
                progress_members=progress, replay_error=replay['maximum_qpos_qvel_ctrl_mocap_error'],
                replay_contact_mismatches=replay['contact_mismatched_ticks'],
                independent_audit=True, bad_contacts=physical['bad_contacts'],
                minimum_clearance_m=physical['minimum_actual_clearance_m'],
                goal_distance_m=physical['goal_distance_m'])


def verify(owner):
    complete = night.read(owner/'COMPLETION.json')
    claim = night.read(owner/'PILOT_ONCE_CLAIM.json')
    worker = night.read(owner/'OWNED_CHILD.json')
    assert complete['closed'] and not owned(owner/'OWNED_CHILD.json')['live']
    assert complete['owner_identity'] == worker and claim['attempts'] == 1
    assert claim['task_id'] == owner.name and claim['formal_assignment']
    proof = night.read(owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json')
    archive = night.read(owner/'formal_sync/REMOTE_CLOSURE.json')
    assert archive == proof and proof['all_actual_Git_block_member_whole_index_SHA']
    assert proof['two_locks_idle'] and proof['REVIEW_exact']
    root = owner.parents[2]
    assert claim['source_freeze_sha256'] == night.sha(root/'SOURCE_FREEZE.json')
    report = night.read(owner/'AFTERNOON_FORMAL_RESULT.json')
    assert report['completion_sha256'] == night.sha(owner/'COMPLETION.json')
    assert report['snapshot_sha256'] == proof['snapshot_sha256'] == night.read(root/'SOURCE_FREEZE.json')['snapshot_sha256']
    result_path = owner/'actual/RESULT.json'
    actual_sha = night.sha(result_path) if result_path.is_file() else None
    assert report['result_sha256'] == complete['result_sha256'] == actual_sha
    result = night.read(result_path) if actual_sha else {}
    record = {}
    total = result.get('new_actual_native')
    if type(total) is int and total > 0 and result.get('fully_recorded_native') == total:
        try:
            record = recorded(owner/'actual', result)
        except (AssertionError, FileNotFoundError, KeyError, ValueError) as error:
            record = dict(full_record_verification_failed=repr(error))
    return dict(
        method=claim['method'], task=claim['task_id'], classification=report['classification'],
        release=proof['release_id'], url=proof['release_url'], members=proof['members'], blocks=proof['blocks'],
        reclaimed_transport_bytes=proof['reclaimed_allocated_bytes'], raw_record=record,
        new_actual_native=result.get('new_actual_native'), fully_recorded=result.get('fully_recorded_native'),
        replayed=result.get('own_replay_native'), audit_passed=(result.get('independent_audit') or {}).get('passed'),
        navigation=result.get('navigation'), error_stop=result.get('error_stop'),
        distance_m=(result.get('physical') or {}).get('goal_distance_m'),
        first_error=result.get('first_error'), secondary_errors=result.get('secondary_errors'),
        worker_returncode=complete['returncode'], host_error=complete.get('host_error'),
    )


if __name__ == '__main__':
    print(json.dumps(verify(Path(sys.argv[1]).absolute()), ensure_ascii=False))
