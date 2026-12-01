"""Exercise the actual repaired quota constructor and cold hold without a plant."""

import json
from pathlib import Path
import subprocess

from experiments.manual_four_lane.owner_budget import require_reservation
from experiments.manual_four_lane_batch.source import cold_case_check
from experiments.v2333_manual_four_cpu.budget import GLOBAL, TASK
from experiments.v2333_manual_four_cpu.quota import build


ROOT = Path(__file__).resolve().parents[2]/'runs/manual_dec01_sccr_frame_qualification'


def read(path):
    return json.loads(path.read_bytes())


def run():
    owner = ROOT/'qualification/SCCR'
    output = owner/'actual'
    record = read(ROOT/'GROUP_RESERVATION.json')
    budget = require_reservation(record)
    result = read(output/'RESULT.json')
    assert result['first_error']['repr'] == "ValueError('GROUP_RESERVATION_AND_REAL_OWN_CENSUS_REQUIRED')"
    assert read(owner/'ONCE.json')['attempts'] == 1
    quota, receipt = build('SCCR', budget, output, measure_own=lambda _:int(
        subprocess.check_output(['du', '-sx', '-B1', str(owner)], timeout=10).split()[0]))
    assert receipt['group_reservation']['global_cap'] == GLOBAL
    assert receipt['group_reservation']['each_task_cap'] == TASK
    proof = cold_case_check(quota(output, read(owner/'LIMITS_DRAFT.json')))
    assert proof['task_allocated_bytes'] > 0
    assert budget.admit_lane('SCCR', own_allocated=1, pending_and_held=TASK-1) == budget.peak
    for method, amount in [('PCBF', 1), ('SCCR', TASK+1)]:
        try:
            budget.admit_lane(method, own_allocated=amount, pending_and_held=0)
        except ValueError:
            pass
        else:
            raise AssertionError((method, amount))
    return dict(actual_quota_builder=True, cold_case_hold=proof, original_failure_retained=True,
                reservation=receipt['group_reservation'], new_physical_steps=0)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))
