"""Count actual once claims, valid outcomes and untouched matched assignments."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT/'runs'
METHODS = ('PSF','PCBF','SCCR','PRIEST')


def read(path):
    return json.loads(path.read_bytes())


def run():
    path = RUNS/'v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json'
    registry = read(path)
    tasks = {row['task']['task_id']:row['task'] for row in registry['tasks']}
    formal = RUNS/'manual_dec01_morning_approval_filters/CORRECTED_FORMAL_RESULT.json'
    reference = read(formal)
    valid = {method:(row['task'],row['result_sha256']) for method,row in reference['outcomes'].items()}
    results = {}
    for method in METHODS:
        consumed = {}
        for path in sorted(RUNS.glob(f'*/assignments/{method}/*/PILOT_ONCE_CLAIM.json')):
            claim = read(path)
            if claim.get('formal_assignment') is not True:
                continue
            task_id = claim['task_id']
            assert task_id in tasks and task_id not in consumed and claim['attempts'] == 1
            owner = path.parent
            completion = read(owner/'COMPLETION.json')
            actual = owner/'actual/RESULT.json'
            digest = sha256(actual.read_bytes()).hexdigest()
            assert completion['closed'] is True and completion['result_sha256'] == digest
            registered = read(owner/'PILOT_TASK.json')
            assert all(registered[key] == tasks[task_id][key] for key in ('case_id','phase','seed','phase_design'))
            consumed[task_id] = ('valid_refusal' if valid.get(method) == (task_id,digest) else 'technical')
        results[method] = dict(closed=len(consumed), unexecuted=len(tasks)-len(consumed),
            consumed=consumed, valid_refusals=sum(v=='valid_refusal' for v in consumed.values()),
            technical=sum(v=='technical' for v in consumed.values()), whole_arrivals=0)
    assert sum(row['closed'] for row in results.values()) == reference['formal48']['closed']
    assert sum(row['technical'] for row in results.values()) == reference['formal48']['technical']
    untouched = sorted(set(tasks).difference(*(row['consumed'] for row in results.values())))
    valid_sets = [{key for key,value in row['consumed'].items() if value=='valid_refusal'} for row in results.values()]
    return dict(per_method=results, matched_valid_filter_pairs=sorted(valid_sets[0]&valid_sets[1]),
                untouched_for_all_four=untouched,
                untouched_course_counts=Counter(tasks[key]['case_id'] for key in untouched),
                formal48=reference['formal48'], common120=reference['common120'],
                mechanism20=reference['mechanism20'], rank_supported=False)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))
