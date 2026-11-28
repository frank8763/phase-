"""Original hold/rollback engine with explicit IN-MEMORY measured-capacity fixture."""
import hashlib,importlib.util,json,os,sys,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program'
sys.path[:0]=[str(R),str(C)]
from combined import CombinedPrefixReservation,KEY
from experiments.v2254_normal_support_capture.normal_contract import Envelope,prefix_and_closure_bytes

def main():
    assert os.sched_getaffinity(0)=={0};out=S/'COMBINED_PREFIX_RESERVATION.json';assert not out.exists()
    origin=R/'experiments/v2252_original32_filter_assembly/granted_quota.py'
    spec=importlib.util.spec_from_file_location('V2255_original_quota',origin);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    headroom=[128090112];measure_calls=[0]
    def fixture_measure(output,limits):
        measure_calls[0]+=1
        # Explicit fixture, no actual du or physical storage admission.
        return 0,limits['storage_limit_bytes']-limits['remaining_archive_download_reserve_bytes']-limits['root_reserve_bytes']-headroom[0]
    m.base.measure=fixture_measure
    limits=dict(storage_limit_bytes=16106127360,maximum_task_evidence_bytes=234881024,remaining_archive_download_reserve_bytes=285212672,root_reserve_bytes=536870912)
    env=Envelope(53,(0,),tuple(range(26)),69,480,464)
    q=m.EvidenceQuota(S,limits);controller=CombinedPrefixReservation(q,env)
    assert set(q.holds)=={KEY}
    first_hold=q.holds[KEY]
    proposal=controller.before_native();before_measure=measure_calls[0]
    q.grant=dict(owner_pid=os.getpid(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),expires_monotonic=time.monotonic()-1,maximum_held_bytes=q._held(),remaining_bytes=0)
    def pending(n):
        return 262144+prefix_and_closure_bytes(env,n)['capture']-prefix_and_closure_bytes(env,0)['capture']
    controller.returned(proposal,rows=1,actual_pending=pending(1))
    assert measure_calls[0]==before_measure and q.holds[KEY]==proposal.held_upper
    try:controller.before_native()
    except AssertionError as error:assert 'BYTE_GRANT_EXPIRED' in str(error)
    else:raise AssertionError('EXPIRED_GRANT_ACCEPTED')
    assert controller.pending is None and q.holds[KEY]==proposal.held_upper
    q.retire_grant()
    controller.begin_stop('segment')
    for _ in range(2200):
        token=controller.before_native();n=controller.rows+1;controller.returned(token,rows=n,actual_pending=pending(n))
    assert controller.mode=='segment_complete'
    held=q.holds[KEY];headroom[0]=held+65536-1
    try:controller.continue_after_segment(original_stopped_verified=True)
    except AssertionError:pass
    else:raise AssertionError('NO_HEADROOM_CONTINUATION_ACCEPTED')
    assert controller.mode=='segment_complete' and q.holds[KEY]==held
    headroom[0]=128090112
    controller.begin_error_stop()
    for _ in range(200):
        token=controller.before_native();n=controller.rows+1;controller.returned(token,rows=n,actual_pending=pending(n))
    assert controller.mode=='error_complete'
    controller.seal_actual(inside_native=False);saved=[]
    def save_capture():
        assert q._held()==0 and KEY in q.spending;saved.append('capture')
    def save_Nplus1():
        assert saved==['capture']and KEY in q.holds and KEY in q.spending;saved.append('Nplus1')
    controller.save_all(save_capture,save_Nplus1)
    assert saved==['capture','Nplus1'] and not q.holds
    for label,action in [('after_saved',controller.before_native),('duplicate_save',lambda:controller.save_all(save_capture,save_Nplus1))]:
        try:action()
        except AssertionError:pass
        else:raise AssertionError(label)
    q2=m.EvidenceQuota(S,limits);failed=CombinedPrefixReservation(q2,env);token=failed.before_native();failed.native_exception(token,returned_known=False)
    try:failed.before_native()
    except AssertionError:pass
    else:raise AssertionError('UNKNOWN_NATIVE_CONTINUED')
    failed.seal_actual(inside_native=False)
    try:failed.save_all(lambda:None,lambda:None)
    except AssertionError as error:assert 'NPLUS1' in str(error)
    else:raise AssertionError('UNKNOWN_NPLUS1_FABRICATED')
    assert KEY in q2.holds
    # Serializer failure is sticky and retains reservation, without retry.
    q3=m.EvidenceQuota(S,limits);broken=CombinedPrefixReservation(q3,env);broken.seal_actual(inside_native=False)
    def fail_save():raise OSError('EXPLICIT_UNIT_SERIALIZER_FAULT')
    try:broken.save_all(fail_save,lambda:None)
    except OSError:pass
    else:raise AssertionError('SERIALIZER_FAILURE_HIDDEN')
    assert KEY in q3.holds and not q3.spending
    try:broken.save_all(lambda:None,lambda:None)
    except AssertionError:pass
    else:raise AssertionError('SERIALIZER_RETRY')
    result=dict(checks_passed=True,scope='ORIGINAL_QUOTA_SOFTWARE_LIFECYCLE_WITH_EXPLICIT_IN_MEMORY_CENSUS_AND_SAVE_CALLBACKS',
        one_combined_hold=True,original_hold_rollback=True,expired_grant_return_no_quota_mutation=True,
        exact_SOFTWARE_segment_callbacks=2200,exact_SOFTWARE_error_callbacks=200,normal_callbacks=1,
        failed_continuation_retains_error_reserve=True,unknown_native_sticky_and_Nplus1_refused=True,
        complete_capture_and_Nplus1_same_spend_before_release=True,serializer_failure_retains_hold_and_refuses_retry=True,
        first_hold=first_hold,fixture_measure_calls=measure_calls[0],all_actual_models_Source_NLP_native_replay_scientific_audit=0,
        source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in [C/'combined.py',C/'check_lifecycle.py',C/'PROTOCOL.md',origin,origin.with_name('base_quota.py')]},
        input_SHA256={},empty_fixture_directories=[],physical_authority=False,formal48_executed=0,
        complete_serializer_driver_Source_capacity_audit_integration=False,created_unix=time.time())
    raw=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(raw)<=4096;out.write_bytes(raw)
    print(json.dumps(dict(checks_passed=True,original_quota=True,segment_callbacks=2200,error_callbacks=200,physical=0)))
if __name__=='__main__':main()
