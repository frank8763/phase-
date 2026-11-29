"""Actual descriptor guards only; no model, saved-case or full auditor call."""
import fcntl,json,os
from .joined import R,LOCKS,verify_locks,audit,RESERVATION,PROOF_CAP

def cpu0():
    assert os.sched_getaffinity(0)=={0}
    try:audit(None,None,None,predictive_arrays=None,quota=None,save_byte_proof=None,global_lock_fds=None)
    except AssertionError as e:assert str(e)=='JOINED_AUDITOR_REQUIRES_CPU2'
    else:raise AssertionError('CPU0_ACCEPTED')
    print(json.dumps(dict(cpu0_adapter_refused_before_context_import=True,context_imported='context'in __import__('sys').modules,model_auditor_calls=0)))

def cpu5():
    assert os.sched_getaffinity(0)=={5};files=[];neg=[]
    def refuse(name,call):
        try:call()
        except (AssertionError,OSError)as e:neg.append(dict(case=name,error_type=type(e).__name__))
        else:raise AssertionError('NEGATIVE_ACCEPTED:'+name)
    try:
        for name in LOCKS:
            f=(R/name).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);files.append(f)
        fds=[f.fileno()for f in files];positive=verify_locks(fds)
        refuse('missing',lambda:verify_locks(None))
        refuse('reversed',lambda:verify_locks(fds[::-1]))
        refuse('duplicate',lambda:verify_locks([fds[0],fds[0]]))
        closed=os.dup(fds[0]);os.close(closed);refuse('closed',lambda:verify_locks([closed,fds[1]]))
        assert verify_locks(fds)==positive
        print(json.dumps(dict(scope='V2279_JOINED_AUDITOR_SOURCE_AND_LOCK_BINDING_ONLY',live_original_lock_descriptors_verified=positive,negative_refusals=neg,
          new_cold_reservation_bytes=RESERVATION,proof_cap_bytes=PROOF_CAP,old_quota_caps_unchanged=True,
          actual_byte_audit_cases=0,original_auditor_calls=0,Source_model_native_replay=0,formal48_executed=0,
          adapter_installed_in_driver=False,full_scientific_auditor_qualified=False,source_witnesses=[],new_credit=0,deleted_paths=[]),separators=(',',':')))
    finally:
        for f in files:f.close()
if __name__=='__main__':{'cpu0':cpu0,'cpu5':cpu5}[__import__('sys').argv[1]]()
