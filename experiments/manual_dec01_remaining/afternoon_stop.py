"""Validate and archive an actual stopped Phase afternoon qualification."""

from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.manual_four_lane_batch.production_capacity import REMAINING_METHODS, task_limit
from experiments.manual_native_prediction_verification.publish_closed import publish


REPO=Path(__file__).resolve().parents[2]


def read(path):
    return json.loads(path.read_bytes())


def stopped(root):
    method = REMAINING_METHODS[root.name]
    owner = root/'qualification'/method
    actual = owner/'actual'
    result_path = actual/'RESULT.json'
    closed = read(owner/'COMPLETION.json')
    once = read(owner/'ONCE.json')
    worker = read(owner/'OWNED_CHILD.json')
    proc = Path('/proc')/str(worker['pid'])/'stat'
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    if (worker['boot_id'] == boot and proc.is_file()
            and proc.read_text().rsplit(')',1)[1].split()[19] == worker['start_ticks']):
        raise ValueError('OWNED_VEHICLE_QUALIFICATION_STILL_RUNNING')
    result = read(result_path)
    frozen = read(root/'SOURCE_FREEZE.json')
    if (closed['closed'] is not True or closed['identity'] != worker or once['attempts'] != 1
            or once['snapshot_sha256'] != frozen['snapshot_sha256']
            or closed['result_sha256'] != sha256(result_path.read_bytes()).hexdigest()
            or read(owner/'LIMITS_DRAFT.json')['maximum_task_evidence_bytes'] != task_limit(method)):
        raise ValueError('ACTUAL_STOP_OWNER_OR_SOURCE_IDENTITY')
    n = result.get('new_actual_native')
    replay = result.get('replay') or {}
    audit = result.get('independent_audit') or {}
    nav = result.get('navigation') or {}
    will_pass = (closed['passed'] is True and result.get('recording_qualification_passed') is True
        and n == result.get('fully_recorded_native') == result.get('own_replay_native') == 2200
        and replay['passed'] is True and replay['maximum_qpos_qvel_ctrl_mocap_error'] <= 1e-8
        and replay['contact_mismatched_ticks'] == 0 and audit.get('passed') is True
        and nav.get('complete_zero_stop_native') == 2200 and nav.get('normal_native') == 0)
    return dict(method=method, passed=bool(will_pass), actual_native=n, replay=replay,
        independent_audit_passed=audit.get('passed') is True, initialization=result.get('canonical_vehicle_initializations'),
        first_error=result.get('first_error'), secondary_errors=result.get('secondary_errors'),
        actual_result_sha256=closed['result_sha256'], snapshot_sha256=frozen['snapshot_sha256'],
        scientific_source_sha256=frozen['scientific_source_sha256'], normal_navigation_native=nav.get('normal_native'),
        new_formal_starts=0)


def archive(root):
    summary=stopped(root)
    method=summary['method']
    report=root/'ROUND_RESULT.json'
    save(report,enc(dict(scope='AFTERNOON_FIXED_STOP_RECORD_REPLAY_AND_AUDIT',
                         outcomes={method:dict(summary,sha256=summary['actual_result_sha256'])},**summary)))
    owner=root/'qualification'/method
    paths=[p for p in owner.rglob('*') if p.is_file() and not p.is_symlink()
           and not {'cache','tmp','analytical_cache','__pycache__'}.intersection(p.relative_to(owner).parts)]
    paths.extend(root/name for name in ('ACTUAL_INPUT_RECOVERY.json','INITIALIZER_GROUP_ONCE.json',
                                       'QUALIFICATION_LAUNCHER_CONSOLE.bin','ROUND_RESULT.json'))
    code=[str(p.relative_to(REPO)) for p in (Path(__file__).resolve(),report,owner/'COMPLETION.json')]
    kind={'manual_dec01_priest_callback_production':'priest-callback',
          'manual_dec01_priest_stream_production':'priest-stream',
          'manual_dec01_priest_low_speed_production':'priest-low-speed',
          'manual_dec01_priest_low_speed_dependency_production':'priest-low-speed-dependency',
          'manual_dec01_priest_signed_origin_production':'priest-signed-origin',
          'manual_dec01_priest_departure_production':'priest-departure',
          'manual_dec01_priest_departure_profile_production':'priest-departure-profile',
          'manual_dec01_priest_departure_straight_production':'priest-departure-straight',
          'manual_dec01_priest_steering_transition_production':'priest-steering-transition'}.get(root.name, method.lower())
    from experiments.manual_dec01_memory import night
    if root.name in night.BY_ROOT:
        kind='dec02-matched-'+method.lower()
    transport=root.with_name(root.name+'_stop_sync')
    try:
        proof=publish(root=transport,tag=f'phase-dec01-afternoon-{kind}-fixed-stop-20261201',
            code=code,members=sorted(set(code)|{str(p.relative_to(REPO)) for p in paths if p.is_file()}),
            summary=dict(summary,commit_message=f'Archive the afternoon {method} fixed-stop qualification',
                release_name=f'Afternoon {method} vehicle recording and replay qualification',
                release_body='Actual bounded qualification with owner, record and audit evidence. Formal assignment has not started.'))
    except RuntimeError as error:
        if not (transport/'RELEASE_RESPONSE.json').is_file():
            raise
        save(transport/'FIRST_READBACK_FAILURE.json',enc(dict(error=repr(error))))
        from experiments.manual_dec01_remaining.recover_publication import run
        proof=run(transport)
    save(root/'RESULT_REMOTE_CLOSURE.json',enc(proof))
    return proof


if __name__=='__main__':
    if os.sched_getaffinity(0)!={5}:
        raise ValueError('AFTERNOON_RESULT_CPU5_ONLY')
    print(json.dumps(archive(Path(sys.argv[1]).absolute()),sort_keys=True))
