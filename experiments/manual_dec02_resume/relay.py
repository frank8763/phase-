"""Handoff the existing frozen queues after a serial publication failure.

This changes host scheduling only. Failed formal/qualification attempts remain
closed, and the previously authorized PRIEST continuation is never repeated.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from experiments.manual_dec02_resume import queue as q
from experiments.manual_dec02_batch_repair.namespace import command

OLD = q.OUT
OUT = q.R/'runs/manual_dec02_resume_relay'
MODULE = 'experiments.manual_dec02_resume.relay'


def configure():
    q.OUT = OUT
    q.MODULE = MODULE


def checkpoint(stage, failures):
    result = q.batch.checkpoint(stage, failures)
    result.update(resume_authorization=str((OLD/'AUTHORIZATION.json').relative_to(q.R)),
                  relay=str(OUT.relative_to(q.R)),
                  priest_continuation=q.batch.read(OLD/'PRIEST_RESULT.json'))
    q.batch.replace(OUT/'LATEST_CHECKPOINT.json', result)
    current = q.batch.read(q.R/'CURRENT_EXPERIMENT.json')
    current.update(status='DEC02_REMAINING_RELAY_'+stage,
                   dec02_resume=dict(checkpoint=str((OUT/'LATEST_CHECKPOINT.json').relative_to(q.R)),
                                     checked=result['checked'],counts=result['counts'],stage=stage))
    q.batch.replace(q.R/'CURRENT_EXPERIMENT.json',current)
    (q.R/'runs/v2152_weekend_research_program/LATEST_HANDOFF.md').write_text(
        '# Phase remaining frozen assignments\n\n'+json.dumps(current['dec02_resume'])+'\n')
    return result


def archive(method, task):
    from experiments.manual_dec02_monitor.finish_parts import run as recover
    owner=q.batch.roots()[method]/'assignments'/method/task
    proof=owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json'
    scope=owner/'formal_sync'
    try:
        if not proof.exists() and (scope/'RELEASE_RESPONSE.json').exists():
            recover(scope,proof)
        q.archive(method,task)
    except Exception:
        # One same-window transport recovery, never another numerical attempt,
        # commit, source publication or replacement of a completed Release.
        once=scope/'PUBLICATION_ONCE.json'
        if proof.exists() or not once.exists() or not (scope/'RELEASE_RESPONSE.json').exists():
            raise
        if time.time()+120 >= q.batch.read(once)['deadline_unix']:
            raise
        recover(scope,proof)
        q.archive(method,task)


def run():
    configure()
    q.checkpoint=checkpoint
    q.night.check_service()
    q.night.verify_versions()
    q.Group().close()
    assert q.batch.read(OUT/'HOST_REMOTE_CLOSURE.json')['all_actual_Git_block_member_whole_index_SHA']
    assert not q.owned(OLD/'ONCE.json')['live']
    assert not any(q.owned(p)['live'] for p in OLD.glob('*.child.json'))
    q.save(OUT/'ONCE.json',q.encoded(dict(q.identity(os.getpid()),attempts=1,
        cutoff=q.night.CUTOFF,close=q.night.CLOSE,registry_sha256=q.night.sha(q.night.REGISTRY))))
    ready=[]
    failures={}
    for method in ('PSF','PCBF','SCCR','PRIEST'):
        qualification=(q.batch.read(OLD/'PRIEST_RESULT.json') if method=='PRIEST'
                       else q.batch.read(q.batch.roots()[method]/'NIGHT_QUALIFICATION.json'))
        if qualification['passed'] and q.evidence_safe(method):
            if method=='PRIEST':
                from experiments.manual_dec01_remaining.departure_gate import verify_admission
                assert q.batch.read(OLD/'PRIEST_REMOTE_CLOSURE.json')['all_actual_Git_block_member_whole_index_SHA']
                verify_admission(q.PRIEST_ROOT,qualification['snapshot_sha256'])
            ready.append(method)
        else:
            failures[method]=dict(stage='preserved_qualification_or_formal_evidence_failure')
    wave=0
    while time.time()<q.night.CUTOFF and time.time()+5410<q.night.CLOSE:
        assignments={}
        for method in ready[:]:
            for task in q.night.IDS:
                owner=q.batch.roots()[method]/'assignments'/method/task
                if (owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').exists():
                    continue
                if (owner/'PILOT_ONCE_CLAIM.json').exists():
                    failures[method]=dict(stage='claimed_without_remote_closure',task=task)
                    ready.remove(method)
                    break
                assignments[method]=task
                break
        if not assignments:
            break
        wave+=1
        receipt=q.batch.reserve(assignments)
        q.save(OUT/f'WAVE_{wave:02d}_RESERVATION.json',q.encoded(dict(receipt,assignments=assignments)))
        q.invoke(f'wave_{wave:02d}','formal',[json.dumps(assignments)],failures)
        for method,task in assignments.items():
            owner=q.batch.roots()[method]/'assignments'/method/task
            if not (owner/'COMPLETION.json').exists():
                failures[method]=dict(stage='formal_launch_or_close',task=task)
                ready.remove(method)
                continue
            code=q.invoke('archive_'+method+'_'+task,'archive',[method,task],failures)
            if code or not q.evidence_safe(method):
                failures[method]=dict(stage='archive_or_evidence',task=task,returncode=code)
                ready.remove(method)
        checkpoint(f'WAVE_{wave:02d}_CLOSED',failures)
    q.save(OUT/'COMPLETION.json',q.encoded(checkpoint('CLOSED',failures)))
    from experiments.manual_dec01_remaining.recover_publication import publish_fresh
    from experiments.manual_dec02_resume.transport import install
    install()
    files=[OUT/'ONCE.json',OUT/'COMPLETION.json',OUT/'LATEST_CHECKPOINT.json']
    files.extend((q.R/'runs').glob('manual_dec02_batch_*/assignments/*/*/POST_ARCHIVE_VERIFICATION.json'))
    names=[str(p.relative_to(q.R)) for p in files]
    proof=publish_fresh(root=OUT/'final_sync',tag='phase-dec02-remaining-relay-final',code=names,members=names,
        summary=dict(commit_message='Close remaining Phase relay',release_name='Remaining Phase relay ledger',
                     release_body='Preserved matched assignments, actual evidence and unexecuted slots.'))
    q.save(OUT/'FINAL_REMOTE_CLOSURE.json',q.encoded(proof))


if __name__=='__main__':
    configure()
    operation,*args=sys.argv[1:]
    if operation=='run':run()
    elif operation=='formal':raise SystemExit(q.formal(json.loads(args[0])))
    elif operation=='archive':archive(*args)
    else:raise ValueError(operation)
