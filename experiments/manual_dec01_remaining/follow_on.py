"""Prepare the immutable lane inputs for the human-approved afternoon round."""

from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

from experiments.manual_dec01_remaining.pairing_readout import run as pairing
from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.manual_four_lane_batch.production_capacity import (
    GLOBAL_BYTES, REMAINING_METHODS, remaining_bound, task_limit,
)
from experiments.v2333_manual_four_cpu.budget import LANES


REPO = Path(__file__).resolve().parents[2]
RUNS = REPO/'runs'
REGISTRY = RUNS/'v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json'
COHORT = RUNS/'manual_dec01_follow_on_comparison/COHORT.json'
ZONE = ZoneInfo('Asia/Shanghai')
CUTOFF = int(datetime(2026, 12, 1, 16, tzinfo=ZONE).timestamp())
CLOSE = int(datetime(2026, 12, 1, 18, tzinfo=ZONE).timestamp())


def read(path):
    return json.loads(path.read_bytes())


def prepare_inputs(root, *, next_common=False):
    from experiments.manual_dec01_remaining import priest_departure
    departure_round = root.name in priest_departure.SOURCE_NAMES
    cutoff, close = (CUTOFF, CLOSE) if not departure_round else (
        int(datetime(2026, 12, 1, 21, 30, tzinfo=ZONE).timestamp()),
        int(datetime(2026, 12, 1, 23, 30, tzinfo=ZONE).timestamp()))
    method = REMAINING_METHODS[root.name]
    if os.sched_getaffinity(0) != {5} or datetime.now(tz=ZONE).timestamp() >= cutoff:
        raise ValueError('FOLLOW_ON_CPU5_AND_OPEN_CUTOFF_REQUIRED')
    ledger = pairing()
    if COHORT.exists():
        cohort = read(COHORT)
        assert cohort['registry_sha256']==sha256(REGISTRY.read_bytes()).hexdigest()
    else:
        tasks = ledger['untouched_for_all_four']
        assert tasks and all(t not in row['consumed'] for t in tasks for row in ledger['per_method'].values())
        cohort = dict(scope='FRESH_MATCHED_FOUR_METHOD_COHORT', methods=list(LANES), tasks=tasks,
            first_task=tasks[0], registry_sha256=sha256(REGISTRY.read_bytes()).hexdigest(),
            prior_formal48=ledger['formal48'], setup_time=datetime.now(tz=ZONE).isoformat())
        COHORT.parent.mkdir(exist_ok=False)
        save(COHORT,enc(cohort))
    if next_common or departure_round:
        candidates = set(ledger['untouched_for_all_four'])
        task_id = next(task for task in cohort['tasks'] if task in candidates)
    else:
        task_id = cohort['first_task']
    assert task_id not in ledger['per_method'][method]['consumed']
    root.mkdir(exist_ok=False)
    template = RUNS/'manual_dec01_morning_approval_filters/assignments/PSF/common_03/LIMITS_DRAFT.json'
    limits = dict(read(template),maximum_task_evidence_bytes=task_limit(method),storage_limit_bytes=GLOBAL_BYTES)
    tasks = {row['task']['task_id']: row['task'] for row in read(REGISTRY)['tasks']}

    def prepare_assignment(folder, identifier):
        owner = root/folder/method/identifier
        owner.mkdir(parents=True)
        save(owner/'PILOT_TASK.json',enc(dict(tasks[identifier],method=method,
             run_id=f'dec01-{folder}-{method}-{identifier}',run_root=str(owner),output=str(owner/'actual'))))
        save(owner/'LIMITS_DRAFT.json',enc(limits))

    prepare_assignment('assignments',task_id)
    save(root/'CAPACITY_PLAN.json',enc(dict(remaining_bound(method), method=method,
                                      capacity_gate_passed=False, approved_task_bytes=task_limit(method))))
    authority = dict(scope='DEC01_AFTERNOON_FRESH_REMAINING_LANE',methods=[method],
        one_lane_at_a_time=True,user_explicitly_authorized=True,all_six_actual_gates_required=True,
        new_repaired_source_qualifications_per_method=1,qualification_maximum_seconds=5400,
        new_vehicle_cutoff_unix=cutoff,latest_close_unix=close,task_cap_bytes=task_limit(method),
        global_cap_bytes=GLOBAL_BYTES,formal_assignments={method:task_id},
        cohort_path=str(COHORT.relative_to(REPO)),cohort_sha256=sha256(COHORT.read_bytes()).hexdigest(),
        automation_stays_cancelled=True,old_once_or_window_reopened=False)
    if departure_round:
        exposed, queries = priest_departure.qualification(root.name)
        prepare_assignment('departure_qualification',exposed)
        authority.update(scope='DEC01_PRIEST_DEPARTURE_FRESH_QUALIFICATION',
            departure_qualification_task=exposed,departure_qualification_maximum_queries=queries,
            minimum_signed_displacement_m=priest_departure.MINIMUM_FORWARD_DISPLACEMENT_M,
            minimum_signed_speed_m_s=priest_departure.MINIMUM_FORWARD_SPEED_M_S,
            authority_text='先验证能实际起步，完整记录、重放和独审通过后用 CPU3 跑下一项共同任务。21:30 停止新增，23:30 收尾。')
        if root.name==priest_departure.TRANSITION_ROOT:
            assert task_id=='common_08'
            authority.update(authority_text='修复转向过渡，保留 common_07 删失；验证完整记录、重放和独审后用 CPU3 后台跑 common_08。',
                             prior_formal_censor_release=464700205)
    save(root/'AUTHORIZATION.json',enc(authority))
    return authority


if __name__=='__main__':
    from experiments.manual_four_lane_batch.qualification import ROOT

    print(json.dumps(prepare_inputs(ROOT),sort_keys=True))
