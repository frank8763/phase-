"""Prospective 12-task matched December 2 confirmation registry."""
from hashlib import sha256
import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REGISTRY = REPO/'runs/manual_dec03c_batch/TASKS_METHODS_LOCKED.json'
PARENT = REPO/'runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json'
SALT = 'PHASE_MATCHED_FOUR_REPAIRED_20261202'


def build():
    old=json.loads(PARENT.read_bytes())
    tasks=[]
    for i,row in enumerate(old['tasks'],1):
        template=row['task']
        d=template['phase_design']
        key=f"{SALT}|{template['case_id']}|{d['direction']}|{d['replicate']}"
        bits=int.from_bytes(sha256(key.encode()).digest()[:8],'big')
        offset=math.pi/2 if d['direction']==-1 else -math.pi/2
        angle=(offset+math.pi*bits/2**64)%(2*math.pi)
        task_id=f'batch02_{i:02d}'
        task=dict(template,phase=angle,task_id=task_id,run_id=task_id,
                  run_root=str(REGISTRY.parent),output=str(REGISTRY.parent/task_id),
                  phase_design=dict(d,key=key,sha256_bits=bits))
        assert (math.cos(angle)>0)==(d['direction']==1)
        tasks.append(dict(task=task,parent_task_id=template['task_id']))
    assert len(tasks)==12 and len({r['task']['phase'] for r in tasks})==12
    assert not {r['task']['phase'] for r in tasks}.intersection(r['task']['phase'] for r in old['tasks'])
    return dict(tag=SALT,methods=['PSF','PCBF','SCCR','PRIEST'],tasks=tasks,
                parent_registry_sha256=sha256(PARENT.read_bytes()).hexdigest(),slot_count=48,
                new_vehicle_cutoff='2026-12-03T12:00:00+08:00',close='2026-12-03T18:00:00+08:00',
                first_outcome_rule='Freeze all method versions before first confirmation, one attempt per method/task. Record all refusals, censors and unexecuted slots.',
                comparison='Matched adapted systems on three known courses, two motion directions and two new phases per direction. Same scene, observation availability, command domain, supervisor, resource clocks, and audit gates.',
                runs_global_cap_bytes=76*1024**3,stage_cpus_reserved=[*range(8,16),*range(24,32)])
