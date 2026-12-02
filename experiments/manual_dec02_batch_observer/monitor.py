"""Maintain honest batch checkpoints and publish one final metadata ledger."""
from collections import Counter
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import time
from zoneinfo import ZoneInfo

R = Path(__file__).resolve().parents[2]
OUT = R/'runs/manual_dec02_batch'
UNIT = 'phase-dec02-batch.service'
ZONE = ZoneInfo('Asia/Shanghai')
CLOSE = datetime(2026, 12, 3, 9, tzinfo=ZONE).timestamp()


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))+'\n').encode()
    temporary = path.with_name('.'+path.name+'.batch-monitor.'+str(os.getpid()))
    with temporary.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def observed():
    snapshot = read(OUT/'LATEST_CHECKPOINT.json') if (OUT/'LATEST_CHECKPOINT.json').is_file() else {}
    stages = {}
    counts = Counter()
    formal = {}
    progress = {}
    registry = read(OUT/'TASKS_METHODS_LOCKED.json')
    tasks = [row['task']['task_id'] for row in registry['tasks']]
    for method in ('PSF', 'PCBF', 'SCCR', 'PRIEST'):
        root = R/'runs'/('manual_dec02_batch_'+method.lower())
        evidence = {}
        for name in ('SOURCE_FREEZE.json', 'ACTUAL_INPUT_RECOVERY.json', 'ROUND_RESULT.json',
                     'READY_REMOTE_CLOSURE.json', 'DEPARTURE_REMOTE_CLOSURE.json',
                     'NIGHT_QUALIFICATION.json'):
            path = root/name
            if path.is_file():
                record = read(path)
                evidence[name] = {k:record[k] for k in ('snapshot_sha256', 'release_id',
                    'all_actual_Git_block_member_whole_index_SHA', 'passed', 'stage', 'error') if k in record}
        for kind in ('qualification', 'online_qualification', 'capacity_qualification', 'departure_qualification'):
            for path in (root/kind).glob('**/COMPLETION.json'):
                evidence[str(path.relative_to(root))] = read(path)
        stages[method] = evidence
        rows = {}
        for task in tasks:
            owner = root/'assignments'/method/task
            proof = owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json'
            if proof.is_file():
                receipt = read(proof)
                result = read(owner/'AFTERNOON_FORMAL_RESULT.json')
                assert receipt['all_actual_Git_block_member_whole_index_SHA']
                assert receipt['snapshot_sha256'] == result['snapshot_sha256']
                value = result['classification']
            elif (owner/'COMPLETION.json').is_file():
                value = 'CLOSED_LOCAL'
            elif (owner/'PILOT_ONCE_CLAIM.json').is_file():
                from experiments.manual_dec02_monitor.checkpoint import owned
                identity = owner/'OWNED_CHILD.json'
                value = 'RUNNING' if identity.is_file() and owned(identity)['live'] else 'CLAIMED_UNCLOSED'
            else:
                value = 'UNEXECUTED'
            rows[task] = value
            counts[value] += 1
            current = owner/'actual/ACTUAL_PROGRESS.json'
            if value in ('RUNNING', 'CLAIMED_UNCLOSED') and current.is_file():
                saved = read(current)
                progress[method+'/'+task] = dict(persisted_native=saved.get('native'),
                    phase=saved.get('phase'), final_native_unknown=True)
        formal[method] = rows
    state = subprocess.run(['systemctl', '--user', 'show', UNIT, '-p', 'ActiveState', '--value'],
                           capture_output=True, text=True, timeout=10).stdout.strip()
    return dict(checked=datetime.now(ZONE).isoformat(), checkpoint=snapshot, observed_stages=stages,
                observed_formal=dict(denominator=48, counts=dict(counts), per_method=formal),
                persisted_formal_progress=progress,
                service_state=state, batch_completion_present=(OUT/'BATCH_COMPLETION.json').is_file(),
                original_cohort=dict(closed=20, whole=0, valid_refusal=11, technical=9, unexecuted=28))


def checkpoint():
    report = observed()
    write(OUT/'LATEST_OBSERVED.json', report)
    current = R/'CURRENT_EXPERIMENT.json'
    data = read(current)
    data['status'] = ('DEC02_REPAIRED_BATCH_RUNNING' if report['observed_formal']['counts'].get('RUNNING')
                      else 'DEC02_REPAIRED_BATCH_'+report['checkpoint'].get('stage', 'PREPARING'))
    data['dec02_repaired_batch_observed'] = report
    write(current, data)
    handoff = R/'runs/v2152_weekend_research_program/LATEST_HANDOFF.md'
    raw = '# December 2 repaired four-method batch\n\n'+json.dumps(report, ensure_ascii=False, sort_keys=True)+'\n'
    temporary = handoff.with_name('.LATEST_HANDOFF.batch-monitor')
    temporary.write_text(raw)
    temporary.replace(handoff)
    return report


def archive(report):
    from experiments.manual_dec01_remaining.recover_publication import publish_fresh
    from experiments.manual_four_lane import publish as transport
    from experiments.manual_four_lane.publish_initializer_inputs import enc, save

    rows = []
    for path in sorted((R/'runs').glob('manual_dec02_batch_*/assignments/*/*/AFTERNOON_FORMAL_REMOTE_CLOSURE.json')):
        proof = read(path)
        result = read(path.parent/'AFTERNOON_FORMAL_RESULT.json')
        assert proof['all_actual_Git_block_member_whole_index_SHA']
        assert proof['snapshot_sha256'] == result['snapshot_sha256']
        rows.append(dict(method=result['method'], task=result['task'], classification=result['classification'],
                         release_id=proof['release_id'], release_url=proof['release_url'],
                         actual_native=result['actual_native'], independent_audit_passed=result['independent_audit_passed']))
    ledger = OUT/'FINAL_OBSERVED_LEDGER.json'
    save(ledger, enc(dict(report, verified_formal=rows)))
    paths = [ledger, OUT/'SOURCE_VIEW.json', OUT/'SAVED_INPUT_REGRESSION.json', Path(__file__).resolve()]
    paths.extend(p for p in (OUT/'FAIRNESS_AUDIT.json',) if p.is_file())
    paths.extend(p for p in (OUT/'BATCH_COMPLETION.json', OUT/'LATEST_CHECKPOINT.json') if p.is_file())
    names = [str(p.relative_to(R)) for p in paths]
    original = transport.api
    def fresh(route, *, value=None):
        if value is not None:
            return original(route, value=value)
        separator = '&' if '?' in route else '?'
        return transport.readonly(lambda:original(route+separator+'phase_read='+str(time.time_ns())), [])
    transport.api = fresh
    proof = publish_fresh(root=OUT/'final_ledger_sync', tag='phase-dec02-repaired-batch-final-ledger',
        code=names, members=names, summary=dict(commit_message='Archive repaired four-method batch observed ledger',
            release_name='Repaired four-method batch observed ledger',
            release_body='Observed task denominators, preserved qualification failures, and existing formal closure references.'))
    save(OUT/'FINAL_LEDGER_REMOTE_CLOSURE.json', enc(proof))


def run():
    assert os.sched_getaffinity(0) == {5}
    since = time.monotonic()
    last = 0.0
    while time.time() < CLOSE:
        if time.monotonic()-last >= 300:
            report = checkpoint()
            last = time.monotonic()
        state = subprocess.run(['systemctl', '--user', 'show', UNIT, '-p', 'ActiveState', '--value'],
                               capture_output=True, text=True, timeout=10).stdout.strip()
        if state not in ('active', 'activating', 'deactivating') and time.monotonic()-since > 30:
            report = checkpoint()
            archive(report)
            return
        time.sleep(10)
    checkpoint()


if __name__ == '__main__':
    run()
