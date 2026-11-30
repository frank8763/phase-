"""Candidate production bodies for a freshly frozen packed-record source."""

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

from experiments.manual_four_lane import packed_auditor_source, production_source
from experiments.manual_four_lane.record_block_access import RecordAccess
from experiments.manual_four_lane.record_block_close import case_bound


BASE = production_source.BASE
LAYOUT = 'PHREC1'


def cold_case_check(quota):
    if quota.grant is not None or quota.holds or quota.spending:
        raise ValueError('PACKED_CASE_MUST_BE_CHECKED_BEFORE_ANY_HOLD')
    bound = case_bound()
    return quota.admit(sum(bound.values())-bound['original_error_metadata'],'PACKED_FULL_CASE_BEFORE_INITIALIZER')


@lru_cache(maxsize=3)
def bodies(method):
    chosen = dict(production_source.bodies(method))
    path = BASE/'driver.py'
    raw = chosen[path]
    edit = production_source.replace_once
    raw = edit(raw,b'from experiments.manual_four_lane.lifecycle import RecordingGate, plan',
               b'from experiments.manual_four_lane.packed_recording_gate import PackedGate as RecordingGate\n'
               b' from experiments.manual_four_lane.record_failure_sink import packed_plan\n'
               b' from experiments.manual_four_lane.packed_driver_source import cold_case_check, audit')
    raw = edit(raw,b'quota.bind_external_names([]);quota.write_enforcement_active=True\n',
               b'quota.bind_external_names([]);quota.write_enforcement_active=True\n cold_case_check(quota)\n')
    raw = edit(raw,b'plan=plan(53,catalog_upper=1048576,error_text_upper=1048576)',b'plan=packed_plan()')
    raw = edit(raw,b"lambda:replay(v,min(time.time()+290,window['absolute_deadline_unix']-600),out/'physics')",
               b"lambda:capture.access.replay(v,replay,initial,min(time.time()+290,window['absolute_deadline_unix']-600),out/'physics')")
    raw = edit(raw,b"lambda:independent_audit(task,audit_input,source,predictive_arrays=binding['predictive_arrays'],quota=quota,save_byte_proof=save)",
               b"lambda:audit(task,audit_input,source,np=np,predictive_arrays=binding['predictive_arrays'],quota=quota,save_byte_proof=save)")
    raw = edit(raw,b'\n      from experiments.manual_four_lane.assembly import independent_audit',b'')
    compile(raw,str(path),'exec',dont_inherit=True)
    chosen[path] = raw
    audited = packed_auditor_source.bodies(method)
    chosen.update(audited)
    if method=='SCCR':
        chosen[BASE/'audit_component.py'] = audited[production_source.SCCR/'audit_component.py']
    return chosen


def audit(task,result,source,*,np,predictive_arrays,quota,save_byte_proof):
    from experiments.manual_four_lane.assembly import require_owner
    from experiments.v2279_joined_independent_auditor_binding.joined import KEY, RESERVATION, verify_locks

    context,guard = require_owner(task,source,purpose='independent_audit')
    verify_locks(context.GLOBAL_LOCK_FDS)
    n = result['new_actual_native']
    if (type(n) is not int or not 0<n<=60000 or quota.holds.get(KEY)!=RESERVATION or KEY in quota.spending
            or result['model_native_inflight_unknown'] or not result['evidence_saved']
            or not result['replay']['passed']):
        raise ValueError('PACKED_SCIENTIFIC_AUDIT_REQUIRES_COMPLETE_REPLAY')
    if result['fully_recorded_native']!=n:
        raise ValueError('PACKED_SCIENTIFIC_AUDIT_RECORD_COUNT')
    out = Path(task['output'])
    if out!=quota.output:
        raise ValueError('PACKED_SCIENTIFIC_AUDIT_FOREIGN_OUTPUT')
    guard.pinned(Path(__file__).resolve())
    path = out/'PHYSICAL_RECORDS.blocks'
    receipt = result['physical']['packed_physical']
    # Independently reread disk after replay, rather than trusting the live writer's object.
    records = RecordAccess(out,path,receipt,np,real_json=context.read)
    proof = packed_auditor_source.verify_produced_fields(records,receipt,actual_native=n,
                                                        own_replay_native=result['own_replay_native'])
    proof.update(scope='INDEPENDENT_PACKED_PHYSICAL_STATE_BITS',physical_chain_sha256=receipt['chain_sha256'])
    name = 'INDEPENDENT_FULL_STATE_BYTE_AUDIT.json'
    with quota.spend(KEY):
        save_byte_proof(name,proof)
    with (out/name).open('rb') as stream:
        raw = stream.read(4097)
        os.fsync(stream.fileno())
    fd = os.open(out,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if len(raw)>4096 or json.loads(raw)!=proof:
        raise ValueError('PACKED_SCIENTIFIC_AUDIT_BIT_PROOF_READBACK')
    quota.release(KEY)
    verify_locks(context.GLOBAL_LOCK_FDS)
    original = context.load('original_independent_audit_with_packed_inputs',BASE/'audit_component.py')
    answer = original.audit(task,result,source,predictive_arrays=predictive_arrays,records=records)
    return dict(answer,independent_saved_byte_proof=dict(path=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
