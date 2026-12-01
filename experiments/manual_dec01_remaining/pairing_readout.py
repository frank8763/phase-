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
    new_outcomes = {'VALID_REFUSAL':'valid_refusal','WHOLE_ARRIVAL':'whole_arrival','TECHNICAL_CENSOR':'technical'}
    afternoon = ['manual_dec01_sccr16_production', 'manual_dec01_priest_callback_production',
                 'manual_dec01_priest_stream_production', 'manual_dec01_priest_low_speed_production',
                 'manual_dec01_priest_low_speed_dependency_production',
                 'manual_dec01_priest_signed_origin_production', 'manual_dec01_priest_departure_production',
                 'manual_dec01_priest_departure_profile_production','manual_dec01_priest_departure_straight_production',
                 'manual_dec01_priest_steering_transition_production']
    additions = {}
    remote_reports = {}
    for folder in afternoon:
        root = RUNS/folder
        if not (root/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
            continue
        report = read(root/'AFTERNOON_FORMAL_RESULT.json')
        closure = read(root/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json')
        assert closure['all_actual_Git_block_member_whole_index_SHA'] is True
        assert closure['snapshot_sha256']==report['snapshot_sha256']
        key = (folder, report['method'], report['task'])
        additions[key] = new_outcomes[report['classification']]
        remote_reports[key] = report
    results = {}
    for method in METHODS:
        consumed = {}
        for path in sorted(RUNS.glob(f'*/assignments/{method}/common_*/PILOT_ONCE_CLAIM.json')):
            claim = read(path)
            if claim.get('formal_assignment') is not True:
                continue
            task_id = claim['task_id']
            assert task_id in tasks and task_id not in consumed and claim['attempts'] == 1
            owner = path.parent
            completion_path = owner/'COMPLETION.json'
            completion = read(completion_path)
            actual = owner/'actual/RESULT.json'
            key=(owner.parents[2].name, method, task_id)
            digest = sha256(actual.read_bytes()).hexdigest() if actual.is_file() else None
            assert completion['closed'] is True and completion['result_sha256'] == digest
            if digest is None:
                report = remote_reports[key]
                assert additions[key]=='technical' and completion['passed'] is False
                assert report['result_sha256'] is None and report['actual_native'] is None
                assert report['completion_sha256']==sha256(completion_path.read_bytes()).hexdigest()
            registered = read(owner/'PILOT_TASK.json')
            assert all(registered[key] == tasks[task_id][key] for key in ('case_id','phase','seed','phase_design'))
            consumed[task_id] = additions.get(key, 'valid_refusal' if valid.get(method) == (task_id,digest) else 'technical')
        results[method] = dict(closed=len(consumed), unexecuted=len(tasks)-len(consumed),
            consumed=consumed, valid_refusals=sum(v=='valid_refusal' for v in consumed.values()),
            technical=sum(v=='technical' for v in consumed.values()),
            whole_arrivals=sum(v=='whole_arrival' for v in consumed.values()))
    closed = sum(row['closed'] for row in results.values())
    technical = sum(row['technical'] for row in results.values())
    whole = sum(row['whole_arrivals'] for row in results.values())
    refused = sum(row['valid_refusals'] for row in results.values())
    assert closed == reference['formal48']['closed']+len(additions)
    assert technical == reference['formal48']['technical']+sum(v=='technical' for v in additions.values())
    untouched = sorted(set(tasks).difference(*(row['consumed'] for row in results.values())))
    valid_sets = [{key for key,value in row['consumed'].items() if value=='valid_refusal'} for row in results.values()]
    return dict(per_method=results, matched_valid_filter_pairs=sorted(valid_sets[0]&valid_sets[1]),
                untouched_for_all_four=untouched,
                untouched_course_counts=Counter(tasks[key]['case_id'] for key in untouched),
                formal48=dict(started=closed,closed=closed,whole=whole,technical=technical,
                              valid_refusals=refused,unexecuted=48-closed),
                common120=dict(closed=72+closed,whole=7+whole,technical=12+technical,
                               valid_refusals=53+refused,unexecuted=48-closed),
                mechanism20=reference['mechanism20'], rank_supported=False)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))
