"""Same frozen four methods, with the explicitly authorized PSF timeout policy."""
import json
import sys

from experiments.manual_dec02_resume import relay, queue as q
from experiments.manual_dec02_resume.psf_timeout_policy import can_continue_after_audit_timeout

OUT=q.R/'runs/manual_dec02_four_continuation'
MODULE='experiments.manual_dec02_resume.four'
original_evidence_safe=q.evidence_safe
original_checkpoint=relay.checkpoint


def checkpoint(stage,failures):
    report=original_checkpoint(stage,failures)
    report['PSF_continuation_authorization']=str((OUT/'AUTHORIZATION.json').relative_to(q.R))
    report['PSF_audit_timeouts_remain_technical_censors']=True
    q.batch.replace(OUT/'LATEST_CHECKPOINT.json',report)
    return report


def evidence_safe(method):
    if original_evidence_safe(method):
        return True
    if method!='PSF' or not q.batch.read(OUT/'AUTHORIZATION.json')['PSF_unused_04_to_12_explicitly_authorized']:
        return False
    for path in (q.batch.roots()[method]/'assignments'/method).glob('*/AFTERNOON_FORMAL_RESULT.json'):
        row=q.batch.read(path)
        if (row.get('independent_audit_passed') is True and row.get('source_unchanged') is True
                and row.get('actual_bad_contacts')==0 and not row.get('secondary_errors')):
            continue
        actual=path.parent/'actual/RESULT.json'
        proof=path.parent/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json'
        if not proof.exists() or not actual.exists():return False
        receipt=q.batch.read(proof)
        if not receipt['all_actual_Git_block_member_whole_index_SHA']:return False
        if row['result_sha256']!=q.night.sha(actual):return False
        if receipt['snapshot_sha256']!=row['snapshot_sha256']:return False
        if not can_continue_after_audit_timeout(row,q.batch.read(actual)):return False
    return True


def configure():
    relay.OUT=OUT
    relay.MODULE=MODULE
    relay.configure()
    q.evidence_safe=evidence_safe
    relay.checkpoint=checkpoint


if __name__=='__main__':
    configure()
    operation,*args=sys.argv[1:]
    if operation=='run':
        from experiments.manual_dec02_resume.review_next_wave import publish_before_next_wave
        checkpoint('SCIENCE_REVIEW_PUBLICATION', {})
        try:
            publish_before_next_wave()
        except Exception as error:
            q.save(OUT/'SCIENCE_REVIEW_PUBLICATION_ERROR.json',q.encoded(dict(error=repr(error))))
            raise
        relay.run()
    elif operation=='formal':raise SystemExit(q.formal(json.loads(args[0])))
    elif operation=='archive':relay.archive(*args)
    else:raise ValueError(operation)
