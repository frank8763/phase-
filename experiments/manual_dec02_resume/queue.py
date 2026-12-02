"""Continue unused assignments of the frozen December 2 batch."""
from collections import Counter
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

from experiments.manual_dec02_batch_repair import supervisor as batch
from experiments.manual_dec02_batch_repair.namespace import command, encoded, save
from experiments.manual_dec02_monitor.checkpoint import owned
from experiments.manual_dec02_stop_archive.close import save_same
from experiments.manual_four_lane.group_owner import identity, quiesce
from experiments.manual_dec01_memory import night
from experiments.v2334_four_lane_io.entry_support import Group

R = batch.R
OUT = R/'runs/manual_dec02_resume'
MODULE = 'experiments.manual_dec02_resume.queue'
PRIEST_ROOT = R/'runs/manual_dec02_batch_priest'
ZONE = ZoneInfo('Asia/Shanghai')


def checkpoint(stage, failures):
    report = batch.checkpoint(stage, failures)
    report['resume_authorization'] = 'runs/manual_dec02_resume/AUTHORIZATION.json'
    report['preserved_initial_batch_completion'] = 'runs/manual_dec02_batch/BATCH_COMPLETION.json'
    report['priest_continuation'] = batch.read(OUT/'PRIEST_RESULT.json') if (OUT/'PRIEST_RESULT.json').exists() else None
    batch.replace(OUT/'LATEST_CHECKPOINT.json', report)
    current = R/'CURRENT_EXPERIMENT.json'
    data = batch.read(current)
    data['status'] = 'DEC02_AUTHORIZED_REMAINING_BATCH_'+stage
    data['dec02_resume'] = dict(checkpoint=str((OUT/'LATEST_CHECKPOINT.json').relative_to(R)),
        checked=report['checked'], counts=report['counts'], stage=stage)
    batch.replace(current, data)
    (R/'runs/v2152_weekend_research_program/LATEST_HANDOFF.md').write_text(
        '# Phase resumed remaining assignments\n\n'+json.dumps(data['dec02_resume'], ensure_ascii=False)+'\n')
    return report


def invoke(label, operation, arguments, failures):
    path = OUT/(label+'.bin')
    with path.open('xb') as stream:
        child = subprocess.Popen([sys.executable, '-B', '-m', MODULE, operation, *arguments],
            cwd=R, env=dict(os.environ), stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
        save(OUT/(label+'.child.json'), encoded(identity(child.pid)))
        last = 0
        try:
            while child.poll() is None:
                if time.time() >= night.CLOSE:
                    raise TimeoutError('ORIGINAL_CALENDAR_CLOSE')
                if time.monotonic()-last > 240:
                    checkpoint(label, failures)
                    last = time.monotonic()
                time.sleep(2)
        except BaseException:
            quiesce(child)
            raise
        stream.flush()
        os.fsync(stream.fileno())
    print(label, child.returncode, datetime.now(ZONE).isoformat(), flush=True)
    return child.returncode


def formal(assignments):
    from experiments.manual_four_lane import group_owner
    from experiments.v2302_integrated_psf_capability import assembly
    from experiments.manual_dec02_monitor.parallel_group import mask_outputs, validate_scope
    prepared = {}
    outputs = {m:batch.roots()[m]/'assignments'/m/task/'actual' for m,task in assignments.items()}
    original_preflight = group_owner.preflight
    original_namespace = assembly.namespace
    original_reserve = night.reserve

    def preflight(method, task):
        row = original_preflight(method, task)
        validate_scope(row, task, outputs[method])
        prepared[method] = row
        return row

    def reserve(active):
        receipt = batch.reserve(active)
        assert set(prepared) == set(active)
        for method, row in prepared.items():
            for other, output in outputs.items():
                if other == method:
                    continue
                assert all(not (R/name).resolve().is_relative_to(output) for name in row[1]['files'])
                assert all(not (R/a['target']).is_relative_to(output) for a in row[1]['aliases'].values())
        return receipt

    def namespace(root, entry, output):
        assert output in outputs.values()
        omitted = [p for p in outputs.values() if p != output]
        for path in omitted:
            path.mkdir(exist_ok=True)
        return mask_outputs(original_namespace(root, entry, output), omitted)

    os.environ['PHASE_UNIFIED_PSF_ROOT'] = 'batch-matched-group'
    group_owner.preflight = preflight
    assembly.namespace = namespace
    night.reserve = reserve
    try:
        return group_owner.run(None, batch_assignments=assignments)
    finally:
        group_owner.preflight = original_preflight
        assembly.namespace = original_namespace
        night.reserve = original_reserve


def archive(method, task):
    from experiments.manual_dec01_remaining import afternoon_formal
    from experiments.manual_dec02_monitor.verify_formal import verify
    from experiments.manual_dec02_resume.transport import install
    install()
    root = batch.roots()[method]
    owner = root/'assignments'/method/task
    afternoon_formal.save = save_same
    if not (owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').exists():
        afternoon_formal.close(root, method, task)
    proof = verify(owner)
    save_same(owner/'POST_ARCHIVE_VERIFICATION.json', encoded(proof))


def evidence_safe(method):
    for path in (batch.roots()[method]/'assignments'/method).glob('*/AFTERNOON_FORMAL_RESULT.json'):
        result = batch.read(path)
        if (result.get('independent_audit_passed') is not True or result.get('source_unchanged') is not True
                or result.get('actual_bad_contacts') != 0 or result.get('secondary_errors')):
            return False
    return True


def run():
    night.check_service()
    night.verify_versions()
    Group().close()
    assert batch.read(OUT/'HOST_REMOTE_CLOSURE.json')['all_actual_Git_block_member_whole_index_SHA']
    assert not any(owned(p)['live'] for p in batch.OUT.glob('*.child.json'))
    save(OUT/'ONCE.json', encoded(dict(identity(os.getpid()), registry_sha256=night.sha(night.REGISTRY),
        cutoff=night.CUTOFF, close=night.CLOSE, attempts=1)))
    ready = [m for m in ('PSF','PCBF','SCCR') if batch.read(batch.roots()[m]/'NIGHT_QUALIFICATION.json')['passed'] and evidence_safe(m)]
    failures = {}
    priest_pending = True
    wave = 0
    while time.time() < night.CUTOFF and time.time()+5410 < night.CLOSE:
        assignments = {}
        for method in ready:
            for task in night.IDS:
                owner = batch.roots()[method]/'assignments'/method/task
                if (owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').exists():
                    continue
                if (owner/'PILOT_ONCE_CLAIM.json').exists():
                    failures[method] = dict(stage='claimed_without_remote_closure', task=task)
                    break
                assignments[method] = task
                break
        if assignments:
            wave += 1
            receipt = batch.reserve(assignments)
            save(OUT/(f'WAVE_{wave:02d}_RESERVATION.json'), encoded(dict(receipt, assignments=assignments)))
            invoke(f'wave_{wave:02d}', 'formal', [json.dumps(assignments)], failures)
            for method,task in assignments.items():
                owner = batch.roots()[method]/'assignments'/method/task
                if not (owner/'COMPLETION.json').exists():
                    failures[method] = dict(stage='formal_launch_or_close', task=task)
                    ready.remove(method)
                    continue
                code = invoke('archive_'+method+'_'+task, 'archive', [method,task], failures)
                if code or not evidence_safe(method):
                    failures[method] = dict(stage='archive_or_evidence', task=task, returncode=code)
                    ready.remove(method)
            checkpoint(f'WAVE_{wave:02d}_CLOSED', failures)
        if priest_pending:
            code = invoke('priest_unused_qualification', 'priest', [], failures)
            priest_pending = False
            if code == 0 and batch.read(OUT/'PRIEST_RESULT.json')['passed']:
                ready.append('PRIEST')
            else:
                failures['PRIEST'] = dict(stage='continued_qualification', returncode=code)
            checkpoint('PRIEST_CONTINUATION_CLOSED', failures)
        elif not assignments:
            break
    report = checkpoint('CLOSED', failures)
    save(OUT/'COMPLETION.json', encoded(report))
    from experiments.manual_dec02_resume.transport import install
    from experiments.manual_dec01_remaining.recover_publication import publish_fresh
    install()
    paths = [OUT/'COMPLETION.json',OUT/'LATEST_CHECKPOINT.json',OUT/'ONCE.json']
    paths.extend((R/'runs').glob('manual_dec02_batch_*/assignments/*/*/POST_ARCHIVE_VERIFICATION.json'))
    paths.extend(p for p in (OUT/'PRIEST_RESULT.json',) if p.is_file())
    names = [str(p.relative_to(R)) for p in paths]
    proof = publish_fresh(root=OUT/'final_sync',tag='phase-dec02-resumed-final-ledger',code=names,members=names,
        summary=dict(commit_message='Close resumed Phase remaining assignments',release_name='Resumed Phase final ledger',
                     release_body='Actual results, censored and unexecuted slots with existing per-assignment archives.'))
    save(OUT/'FINAL_REMOTE_CLOSURE.json',encoded(proof))


if __name__ == '__main__':
    operation, *args = sys.argv[1:]
    if operation == 'run':
        run()
    elif operation == 'formal':
        raise SystemExit(formal(json.loads(args[0])))
    elif operation == 'archive':
        archive(*args)
    elif operation == 'priest':
        from experiments.manual_dec02_resume.priest import run as qualification
        raise SystemExit(qualification())
    else:
        raise ValueError(operation)
