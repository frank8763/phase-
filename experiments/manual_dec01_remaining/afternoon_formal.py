"""Close and publish one actual afternoon formal assignment."""

import json
import os
from pathlib import Path
import sys

from experiments.manual_dec01_remaining.afternoon_peer import read,sha
from experiments.manual_dec01_remaining.recover_publication import publish_fresh
from experiments.manual_four_lane.publish_initializer_inputs import enc,save


R=Path(__file__).resolve().parents[2]


def close(root, method, task_id=None):
    if os.sched_getaffinity(0)!={5}:
        raise ValueError('AFTERNOON_FORMAL_CLOSURE_CPU5')
    auth=read(root/'AUTHORIZATION.json')
    from experiments.manual_dec01_memory import night
    matched=root.name in night.BY_ROOT
    if matched:
        if method!=night.BY_ROOT[root.name] or task_id not in auth['formal_task_ids'] or task_id not in night.IDS:
            raise ValueError('Formal closure does not match the prospectively registered assignment')
    elif task_id is not None:
        raise ValueError('Historical source must use its original assignment')
    else:
        task_id=auth['formal_assignments'][method]
    owner=root/'assignments'/method/task_id
    actual=owner/'actual'
    once=read(owner/'PILOT_ONCE_CLAIM.json')
    closure=read(owner/'COMPLETION.json')
    owned=read(owner/'OWNED_CHILD.json')
    proc=Path('/proc')/str(owned['pid'])/'stat'
    if (proc.exists() and owned['boot_id']==Path('/proc/sys/kernel/random/boot_id').read_text().strip()
            and proc.read_text().rsplit(')',1)[1].split()[19]==owned['start_ticks']):
        raise ValueError('FORMAL_OWNED_PROCESS_RUNNING')
    path=actual/'RESULT.json'
    result=read(path) if path.is_file() else {}
    if (once['formal_assignment'] is not True or once['task_id']!=task_id or closure['closed'] is not True
            or closure['owner_identity']!=owned or closure['result_sha256']!=(sha(path) if result else None)):
        raise ValueError('AFTERNOON_FORMAL_IDENTITY_OR_CHAIN')
    total=result.get('new_actual_native')
    replay=result.get('replay') or {}
    audit=result.get('independent_audit') or {}
    physical=result.get('physical') or {}
    first=result.get('first_error') or {}
    nav=result.get('navigation') or {}
    genuine=(type(total) is int and total>0 and result.get('fully_recorded_native')==total
         and result.get('own_replay_native')==total and replay.get('passed') is True
         and replay['maximum_qpos_qvel_ctrl_mocap_error']<=1e-8 and replay['contact_mismatched_ticks']==0
         and audit.get('passed') is True and not result.get('secondary_errors')
         and physical.get('bad_contacts')==0 and closure.get('host_error') is None
         and closure.get('source_unchanged') is True)
    whole=bool(genuine and result.get('whole_navigation_passed') and nav.get('complete_zero_stop_native')==2200)
    known_refusals=('COMMON_NOMINAL_PATH_NOT_FOUND','COMMON_CURRENT_PATH_REVALIDATION_REFUSED',
        'COMMON_NOMINAL_CURRENT_ROUTE_REVALIDATION_REFUSED','COMMON_METHOD_NUMERICAL_OR_HARD_GEOMETRY_REFUSED',
        'COMMON_CURRENT_CYCLE_COMPLETE_STOP_REFUSED','COMMON_CURRENT_5_PLUS2200_REFUSED',
        'COMMON_CURRENT_MEASURED_COMPLETE_STOP_REFUSED','COMMON_WHOLE_GOAL_STOP_REFUSED',
        'COMMON_CURRENT_QUERY_LIMIT_BEFORE_ORIGINAL_GOAL')
    refusal=bool(genuine and not whole and any(reason in first.get('error','') for reason in known_refusals)
                 and (result.get('error_stop') or {}).get('applied')==200)
    summary=dict(method=method,task=task_id,actual_native=total,whole=whole,
        classification='WHOLE_ARRIVAL' if whole else 'VALID_REFUSAL' if refusal else 'TECHNICAL_CENSOR',
        first_error=first,secondary_errors=result.get('secondary_errors'),replay=replay,
        independent_audit_passed=audit.get('passed') is True,actual_bad_contacts=physical.get('bad_contacts'),
        normal_native=audit.get('normal_native_with_current_admission'),source_unchanged=closure.get('source_unchanged'),
        snapshot_sha256=read(root/'SOURCE_FREEZE.json')['snapshot_sha256'],
        completion_sha256=sha(owner/'COMPLETION.json'), result_sha256=closure['result_sha256'],
        host_completion_error=closure.get('host_error'), worker_returncode=closure.get('returncode'))
    tracked=[Path(__file__).resolve(),owner/'COMPLETION.json',owner/'PILOT_ONCE_CLAIM.json',owner/'OWNED_CHILD.json']
    if not result and (method, task_id)==('PRIEST', 'common_06'):
        from experiments.manual_dec01_remaining import priest_interrupted_prefix

        prefix=priest_interrupted_prefix.run(root)
        if prefix['completion_sha256']!=summary['completion_sha256']:
            raise ValueError('INTERRUPTED_COMPLETION_CHANGED')
        evidence=root/'FORMAL_INTERRUPTED_PREFIX.json'
        save(evidence,enc(prefix))
        tracked.extend([Path(priest_interrupted_prefix.__file__),evidence,Path(__file__).with_name('pairing_readout.py')])
        summary['verified_interrupted_prefix_sha256']=sha(evidence)
    report=(owner if matched else root)/'AFTERNOON_FORMAL_RESULT.json'
    save(report,enc(summary))
    items=[p for p in owner.rglob('*') if p.is_file() and not p.is_symlink()
           and not {'tmp','cache','analytical_cache','__pycache__'}.intersection(p.relative_to(owner).parts)]
    items.extend(root/name for name in ('FORMAL_LAUNCHER_CONSOLE.bin','READY_REMOTE_CLOSURE.json',
        'FORMAL_SUPERVISOR_CHILD.json','PIPELINE_ONCE.json','AUTHORIZATION.json','CPU_OWNED_SHELL_PINNING.json',
        'CHECKPOINT_COMMON06_CPU_PARTITION_AND_READBACK.json'))
    tracked.append(report)
    proof=publish_fresh(root=(owner/'formal_sync' if matched else root.with_name(root.name+'_formal_sync')),
        tag=f'phase-dec01-afternoon-{method.lower()}-{task_id}-formal-20261201',
        code=[str(p.relative_to(R)) for p in tracked],
        members=sorted({str(p.relative_to(R)) for p in items+tracked if p.is_file()}),
        summary=dict(summary,commit_message=f'Archive afternoon {method} {task_id} formal evidence',
                     release_name=f'Afternoon {method} {task_id} formal result',
                     release_body='Actual formal assignment with preserved failures, physical traces and audit evidence.'))
    save((owner if matched else root)/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json',enc(proof))
    return dict(summary,release=proof['release_id'])


if __name__=='__main__':
    print(json.dumps(close(Path(sys.argv[1]).absolute(),sys.argv[2]),sort_keys=True))
