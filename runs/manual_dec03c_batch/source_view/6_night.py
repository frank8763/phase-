"""Immutable inputs and shared budget for the December 2 matched experiment."""
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import time

from experiments.manual_dec01_memory.cohort import PARENT, REGISTRY
from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.v2333_manual_four_cpu.budget import LANES, ROOT_RESERVE, TRANSPORT

R = Path(__file__).resolve().parents[2]
COHORT = REGISTRY.parent/'COHORT.json'
VERSIONS = REGISTRY.parent/'METHOD_VERSIONS.json'
ROOTS = {method:'manual_dec03c_batch_'+method.lower() for method in LANES}
SOURCES = {'matched-'+method.lower():root for method,root in ROOTS.items()}
BY_ROOT = {root:method for method,root in ROOTS.items()}
UNIT = 'phase-dec03c-batch.service'
IDS = tuple(f'batch02_{i:02d}' for i in range(1,13))
CUTOFF = int(datetime.fromisoformat('2026-12-03T12:00:00+08:00').timestamp())
CLOSE = int(datetime.fromisoformat('2026-12-03T18:00:00+08:00').timestamp())


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def task_registry(root, task):
    if task not in IDS:
        return PARENT
    if root.name not in BY_ROOT:
        raise ValueError('New matched assignments require their own frozen source')
    return REGISTRY


def prepare(method):
    from experiments.manual_four_lane_batch.production_capacity import GLOBAL_BYTES, remaining_bound, task_limit
    from experiments.manual_four_lane.group_owner import require_unconsumed_formal

    root = R/'runs'/ROOTS[method]
    r = read(REGISTRY)
    rows = {row['task']['task_id']:row['task'] for row in r['tasks']}
    assert os.sched_getaffinity(0)=={5} and time.time()<CUTOFF
    assert tuple(rows)==IDS and set(r['methods'])==set(LANES) and r['parent_registry_sha256']==sha(PARENT)
    assert read(REGISTRY)['tag']=='PHASE_MATCHED_FOUR_REPAIRED_20261202'
    common = dict(scope='FRESH_MATCHED_FOUR_METHOD_COHORT',tasks=list(IDS),methods=list(LANES),
                  registry_path=str(REGISTRY.relative_to(R)),registry_sha256=sha(REGISTRY))
    if not COHORT.exists():
        save(COHORT,enc(common))
    assert read(COHORT)==common
    for task_id in IDS:
        require_unconsumed_formal(method,task_id)
    root.mkdir()
    previous=R/'runs/manual_dec01_morning_approval_filters'
    limits=dict(read(previous/'assignments/PSF/common_03/LIMITS_DRAFT.json'),
                maximum_task_evidence_bytes=task_limit(method),storage_limit_bytes=GLOBAL_BYTES)
    def assignment(task,folder):
        tid=task['task_id']
        out=root/folder/method/tid
        out.mkdir(parents=True)
        save(out/'PILOT_TASK.json',enc(dict(task,method=method,run_id='night-'+method+'-'+tid,
             run_root=str(out),output=str(out/'actual'))))
        save(out/'LIMITS_DRAFT.json',enc(limits))
    for task in rows.values():
        assignment(task,'assignments')
    auth=dict(scope='DEC02_MATCHED_FOUR',methods=[method],formal_task_ids=list(IDS),
              formal_assignments={method:IDS[0]},one_lane_at_a_time=True,global_cap_bytes=GLOBAL_BYTES,
              task_cap_bytes=task_limit(method),new_vehicle_cutoff_unix=CUTOFF,latest_close_unix=CLOSE,
              user_explicitly_authorized=True,all_six_actual_gates_required=True,
              new_repaired_source_qualifications_per_method=1,qualification_maximum_seconds=5400,
              cohort_path=str(COHORT.relative_to(R)),cohort_sha256=sha(COHORT),registry_sha256=sha(REGISTRY),
              previous_formal_slots_retained=True)
    if method=='PRIEST':
        previous_task=next(row['task'] for row in read(PARENT)['tasks'] if row['task']['task_id']=='common_07')
        assignment(previous_task,'departure_qualification')
        auth.update(departure_qualification_task='common_07',departure_qualification_maximum_queries=24)
    if method in ('PSF','PCBF'):
        grant=read(previous/'QUALIFICATION_AUTHORIZATION.json')
        save(root/'QUALIFICATION_AUTHORIZATION.json',enc(dict(grant,methods=[method],
             inputs={method:grant['inputs'][method]},comparators={method:grant['comparators'][method]},
             fixed_stop_origin_source=str(root.relative_to(R)),new_start_cutoff=CUTOFF,latest_close=CLOSE)))
    save(root/'CAPACITY_PLAN.json',enc(dict(remaining_bound(method),method=method,capacity_gate_passed=False)))
    save(root/'AUTHORIZATION.json',enc(auth))
    return root


def matched_sources(root):
    """Include the prospective tasks, actual memory gate and executable dependencies."""
    method=BY_ROOT[root.name]
    names=[REGISTRY,COHORT,*Path(__file__).parent.glob('*.py'),root/'AUTHORIZATION.json']
    # Each confirmation uses the byte-identical held-out registry and frozen implementation.
    for owner in [*sorted((root/'assignments'/method).iterdir()),*sorted((root/'departure_qualification'/method).glob('*'))]:
        names.extend([owner/'PILOT_TASK.json',owner/'LIMITS_DRAFT.json'])
    if method=='PRIEST':
        probe=R/'runs/manual_dec01_memory_comparison'
        names.extend([probe/'RESULT_REMOTE_CLOSURE.json',probe/'RESULT.json'])
        names.extend((R/'experiments/manual_dec01_remaining'/f) for f in
                     ('priest_departure.py','departure_gate.py','departure_supervisor.py','departure_archive_recovery.py'))
    if method in ('PSF','PCBF'):
        grant_path=root/'QUALIFICATION_AUTHORIZATION.json'
        grant=read(grant_path)
        names.extend((grant_path,R/grant['inputs'][method],R/grant['comparators'][method]))
    from experiments.manual_dec03c_batch_repair.namespace import HERE,MANIFEST
    names.extend([MANIFEST,MANIFEST.parent/'SAVED_INPUT_REGRESSION.json',HERE/'PROTOCOL.md',*HERE.glob('*.py')])
    names.extend(R/v['physical'] for v in read(MANIFEST)['overlay'].values())
    return {str(p.relative_to(R)) for p in names}


def versions():
    data={}
    for method,name in ROOTS.items():
        root=R/'runs'/name
        core=read(root/'SOURCE_FREEZE.json')
        assert core['methods']==[method] and core['snapshot_sha256']==sha(root/'FROZEN_SOURCE_INPUTS.json.gz')
        data[method]=dict(source_sha256=core['scientific_source_sha256'],snapshot_sha256=core['snapshot_sha256'])
    return dict(registry_sha256=sha(REGISTRY),methods=data,cutoff=CUTOFF,close=CLOSE)


def verify_versions():
    if read(VERSIONS)!=versions():
        raise ValueError('Prespecified method versions changed')


def live_capacity(methods):
    from experiments.manual_four_lane.owner_budget import PREPARATION_CAP, SHARED_METADATA_CAP
    from experiments.manual_four_lane_batch.production_capacity import GLOBAL_BYTES, task_limit
    used=int(subprocess.check_output(['du','-sx','-B1',str(R/'runs')],timeout=30).split()[0])
    charged=max(used,15011893248+PREPARATION_CAP+SHARED_METADATA_CAP)
    return dict(used=used,peak=charged+sum(task_limit(m) for m in methods)+ROOT_RESERVE+TRANSPORT,cap=GLOBAL_BYTES)


def check_service():
    from experiments.manual_dec01_remaining.departure_supervisor import require_service
    require_service(UNIT)
    cg=Path('/sys/fs/cgroup')/Path('/proc/self/cgroup').read_text().strip().split('::')[1].lstrip('/')
    if int((cg/'memory.max').read_text())>8*1024**3 or int((cg/'memory.swap.max').read_text())!=0:
        raise ValueError('Matched Phase service memory is unbounded')


def reserve(methods):
    check_service()
    verify_versions()
    size=live_capacity(methods)
    if size['peak']>size['cap']:
        raise ValueError('Combined formal record reservation exceeds 44 GiB')
    return size


def deadlines(prepared, now):
    for method,(context,core,*_) in prepared.items():
        auth=context.frozen(context.SOURCE/'AUTHORIZATION.json',core['files'])
        if not (context.SOURCE.name==ROOTS[method] and core['capture_layout']=='PHREC1_BATCH'
                and auth['scope']=='DEC02_MATCHED_FOUR' and auth['methods']==[method]
                and auth['all_six_actual_gates_required'] and auth['user_explicitly_authorized']
                and auth['new_vehicle_cutoff_unix']==CUTOFF and auth['latest_close_unix']==CLOSE):
            raise ValueError('Matched source, lane or authorized deadlines differ')
    if now>=CUTOFF or now+5400>CLOSE:
        raise ValueError('Matched vehicle start window closed')
    reserve(prepared)
    return CUTOFF,CLOSE


def filter_command(peer):
    if not (peer.get('passed') is True and peer.get('original_saved_numerical_answer_equal') is True
            and peer.get('fixed_stop_origin_same_snapshot') is True
            and peer['fixed_stop_origin']['snapshot_sha256']==peer['snapshot_sha256']):
        raise ValueError('Matched filter requires the audited same-source online reply')
    return peer['reply']['answer']['proposal']['raw_request']
