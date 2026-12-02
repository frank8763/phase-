"""Explicit user-authorized queue continuation; never an audit PASS override."""


def can_continue_after_audit_timeout(report, actual):
    errors=actual.get('secondary_errors') or []
    count=actual.get('new_actual_native')
    replay=actual.get('replay') or {}
    physical=actual.get('physical') or {}
    batch=actual.get('batch_records') or {}
    error_stop=actual.get('error_stop_progress') or {}
    stop_complete=(actual.get('final_stop_executed') is True or
        (error_stop.get('complete200') is True and error_stop.get('closed') is True
         and error_stop.get('step_inflight_unknown') is False
         and error_stop.get('applied')==200
         and type(error_stop.get('origin_native')) is int
         and error_stop['origin_native']+200==count))
    first=actual.get('first_error')
    normal_refusal=(first is None or
        (first.get('stage')=='normal' and
         first.get('error')=="AssertionError('COMMON_METHOD_NUMERICAL_OR_HARD_GEOMETRY_REFUSED')"))
    return bool(
        report.get('method')=='PSF' and report.get('classification')=='TECHNICAL_CENSOR'
        and report.get('host_completion_error') is None
        and report.get('source_unchanged') is True and actual.get('source_unchanged') is True
        and report.get('actual_bad_contacts')==0 and physical.get('bad_contacts')==0
        and physical.get('minimum_actual_clearance_m',-1)>=.15
        and physical.get('minimum_self_margin_m',-1)>=0
        and normal_refusal and actual.get('closed') is True
        and actual.get('model_native_inflight_unknown') is False
        and actual.get('initializer_inflight_unknown') is False
        and actual.get('canonical_nplus1_complete') is True
        and stop_complete and actual.get('prediction_evidence_closed') is True
        and 0<=physical.get('final_translation_speed_m_s',float('inf'))<=.003
        and physical.get('root_guard_native_count')==count
        and type(count) is int and count>0
        and count==actual.get('fully_recorded_native')==actual.get('own_replay_native')
        and physical.get('fully_recorded_native')==count
        and (physical.get('packed_physical') or {}).get('canonical_complete') is True
        and (batch.get('independent') or {}).get('all_raw_bytes_SHA_verified') is True
        and replay.get('passed') is True and replay.get('replay_native')==count
        and replay.get('contact_mismatched_ticks')==0
        and 0<=replay.get('maximum_qpos_qvel_ctrl_mocap_error',float('inf'))<=1e-8
        and actual.get('independent_audit_budget_s')==1000
        and len(errors)==1
        and errors[0].get('stage')=='ORIGINAL_COMPONENT_INDEPENDENT_AUDIT'
        and errors[0].get('error') in {
            "TimeoutError('ORIGINAL_CONTRACT_ROOT_OR_STAGE_DEADLINE')",
            "AssertionError('BYTE_GRANT_EXPIRED')",
        }
        and report.get('secondary_errors')==errors)


def regression(report,actual):
    from copy import deepcopy
    assert can_continue_after_audit_timeout(report,actual)
    changes=[
        ('source_unchanged',False),('prediction_evidence_closed',False),
        ('canonical_nplus1_complete',False),('fully_recorded_native',0),
        ('model_native_inflight_unknown',True),('independent_audit_budget_s',1200),
        ('first_error',dict(stage='normal',error='ACTUAL_SAFETY_BOUND_FAILED')),
    ]
    for key,value in changes:
        broken=deepcopy(actual);broken[key]=value
        assert not can_continue_after_audit_timeout(report,broken),key
    for section,key,value in [
        ('error_stop_progress','complete200',False),
        ('physical','minimum_actual_clearance_m',.149),
        ('physical','minimum_self_margin_m',-.001),
        ('physical','bad_contacts',1),('replay','passed',False),
        ('replay','maximum_qpos_qvel_ctrl_mocap_error',1e-7),
        ('replay','contact_mismatched_ticks',1),
    ]:
        broken=deepcopy(actual);broken[section][key]=value
        assert not can_continue_after_audit_timeout(report,broken),(section,key)
    for error in [dict(stage='ORIGINAL_COMPONENT_INDEPENDENT_AUDIT',error='AssertionError()'),
                  dict(stage='NUMERICAL_REPLAY',error="TimeoutError('ORIGINAL_CONTRACT_ROOT_OR_STAGE_DEADLINE')")]:
        broken=deepcopy(actual);broken['secondary_errors']=[error]
        row=deepcopy(report);row['secondary_errors']=[error]
        assert not can_continue_after_audit_timeout(row,broken)
    return dict(real_saved_timeout_continuation=True,rejected_other_failures=16,
                classification_unchanged=report['classification'],audit_pass_not_granted=True)
