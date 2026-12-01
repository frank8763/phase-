"""Close the complete same-source PRIEST departure trial before formal admission."""

import os
from pathlib import Path

from experiments.manual_dec01_remaining.afternoon_peer import read, sha
from experiments.manual_dec01_remaining.priest_departure import qualification
from experiments.manual_dec01_remaining.recover_publication import publish_fresh
from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.v2334_four_lane_io.entry_support import Group


REPO = Path(__file__).resolve().parents[2]


def evidence(root):
    task, queries = qualification(root.name)
    normal = 5*queries
    owner = root/'departure_qualification'/'PRIEST'/task
    completion_path = owner/'COMPLETION.json'
    completion = read(completion_path)
    once = read(owner/'PILOT_ONCE_CLAIM.json')
    result_path = owner/'actual/RESULT.json'
    result = read(result_path) if result_path.is_file() else {}
    digest = sha(result_path) if result else None
    if (completion['closed'] is not True or completion['owner_identity'] != read(owner/'OWNED_CHILD.json')
            or completion['result_sha256'] != digest or once['attempts'] != 1
            or once['formal_assignment'] is not False or once['task_id'] != task
            or once['source_freeze_sha256'] != sha(root/'SOURCE_FREEZE.json')):
        raise ValueError('PRIEST_DEPARTURE_COMPLETION_CHAIN')
    audit = result.get('independent_audit') or {}
    replay = result.get('replay') or {}
    movement = audit.get('departure_qualification') or {}
    physical = result.get('physical') or {}
    total = normal + 2200
    complete = bool(completion['passed'] and completion['host_error'] is None
        and completion['source_unchanged'] and result.get('passed') is True
        and result.get('whole_navigation_passed') is False and not result.get('secondary_errors')
        and result.get('first_error') is None and physical.get('bad_contacts') == 0
        and result.get('new_actual_native') == result.get('fully_recorded_native') == result.get('own_replay_native') == total
        and replay.get('passed') is True and replay['maximum_qpos_qvel_ctrl_mocap_error'] <= 1e-8
        and replay['contact_mismatched_ticks'] == 0 and audit.get('passed') is True
        and movement.get('passed') is True and movement['normal_native'] == normal
        and movement['stop_native'] == 2200)
    return owner, dict(passed=complete, task=task, method='PRIEST', formal_starts=0,
        result_sha256=digest, completion_sha256=sha(completion_path), first_error=result.get('first_error'),
        secondary_errors=result.get('secondary_errors'), host_error=completion['host_error'], movement=movement,
        actual_native=result.get('new_actual_native'), exact_replay=replay, bad_contacts=physical.get('bad_contacts'),
        independent_audit_passed=audit.get('passed') is True,
        snapshot_sha256=read(root/'SOURCE_FREEZE.json')['snapshot_sha256'])


def archive(root):
    if os.sched_getaffinity(0) != {5}:
        raise ValueError('PRIEST_DEPARTURE_ARCHIVE_CPU5')
    Group().close()
    owner, summary = evidence(root)
    report = root/'DEPARTURE_QUALIFICATION_RESULT.json'
    save(report, enc(summary))
    items = [p for p in owner.rglob('*') if p.is_file() and not p.is_symlink()
             and not {'tmp','cache','analytical_cache','__pycache__'}.intersection(p.relative_to(owner).parts)]
    tracked = [report, owner/'COMPLETION.json', owner/'PILOT_ONCE_CLAIM.json', owner/'OWNED_CHILD.json']
    selected = items + tracked + [root/'DEPARTURE_CONSOLE.bin', root/'READY_REMOTE_CLOSURE.json']
    output = root.with_name(root.name+'_movement_sync')
    kind = {'manual_dec01_priest_departure_straight_production':'straight',
            'manual_dec01_priest_steering_transition_production':'steering-transition'}.get(root.name,'profile')
    from experiments.manual_dec01_memory import night
    if root.name==night.ROOTS['PRIEST']:
        kind='dec02-matched'
    try:
        proof = publish_fresh(root=output,tag=f'phase-dec01-priest-departure-{kind}-movement-20261201',
            code=[str(p.relative_to(REPO)) for p in tracked],
            members=sorted({str(p.relative_to(REPO)) for p in selected if p.is_file()}),
            summary=dict(summary, commit_message='Archive PRIEST departure, stop, replay and audit qualification',
                         release_name='PRIEST vehicle departure qualification',
                         release_body='Bounded adaptation test on an exposed task with exact same-source records.'))
    except RuntimeError as error:
        if not (output/'RELEASE_RESPONSE.json').exists():
            raise
        save(output/'FIRST_READBACK_FAILURE.json',enc(dict(error=repr(error))))
        from experiments.manual_dec01_remaining.departure_archive_recovery import recover
        proof = recover(output)
    save(root/'DEPARTURE_REMOTE_CLOSURE.json', enc(dict(proof, report_sha256=sha(report))))
    return summary


def verify_admission(root, snapshot_sha):
    report = root/'DEPARTURE_QUALIFICATION_RESULT.json'
    proof = read(root/'DEPARTURE_REMOTE_CLOSURE.json')
    _, measured = evidence(root)
    if (measured['passed'] is not True or read(report) != measured
            or measured['snapshot_sha256'] != snapshot_sha or proof['snapshot_sha256'] != snapshot_sha
            or proof['report_sha256'] != sha(report) or proof['release_id'] <= 0
            or proof['all_actual_Git_block_member_whole_index_SHA'] is not True):
        raise ValueError('PRIEST_COMPLETE_VERIFIED_DEPARTURE_REQUIRED_BEFORE_FORMAL')
