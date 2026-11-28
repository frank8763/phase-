"""Finite unit fault injection, real WriteProxy byte route into RAM only."""
import copy,datetime,hashlib,importlib.util,io,json,os,signal
from pathlib import Path
from types import SimpleNamespace
from observer import AllExceptionCapture,exception_chain
from reserved_sink import ReservedFailureSink,KEY,TOTAL,BLOCK
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
OUT=S/'ALL_EXCEPTION_IMPLEMENTATION_UNIT.json'

class Injected(RuntimeError):pass

class Toy:
    def __init__(self,stage=None):
        self.d=SimpleNamespace(time=0.,qpos=[0.],qvel=[0.],ctrl=[0.],mocap_pos=[],mocap_quat=[])
        self.count=0;self.rows=[];self.contacts=[];self.stage=stage;self.native_calls=0;self.error=Injected(stage)
    def native(self):
        self.native_calls+=1;self.d.qpos[0]+=1.;self.d.time+=.01
        if self.stage=='inflight_unknown':raise self.error
    def step(self,*args,**kwargs):
        if self.stage=='before_native':raise self.error
        self.native();self.count+=1
        for stage in ['audit','actor','travel','previous','ctrl','command','row']:
            if stage=='command':self.contacts.append([(1,2,'support',0.)])
            if stage==self.stage:raise self.error
        self.rows.append({'original':True})

class QuotaUnitFixture:
    """NO disk census, actual reservation or physical admission is performed."""
    def __init__(self):self.output=S;self.grant=None;self.holds={};self.refused=0
    def hold(self,key,amount):self.holds[key]=amount
    def charge_write(self,path,size):self.refused+=1;raise Injected('NORMAL_GRANT_EXPIRED_FIXTURE')

def check():
    assert os.sched_getaffinity(0)=={0}and not OUT.exists()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('IMPLEMENTATION120S')));signal.alarm(120)
    positive=[];negative=[];family_rows=[]
    def denied(name,fn):
        try:fn()
        except(AssertionError,RuntimeError):negative.append(name)
        else:raise AssertionError('NEGATIVE_ACCEPTED:'+name)
    for stage in ['audit','actor','travel','previous','ctrl','command','row']:
        toy=Toy(stage);phase=['normal'];saved=[]
        def sink(record):
            saved.append(copy.deepcopy(record));return dict(complete_original_failure_capture=True,UNIT_FIXTURE_ONLY=True)
        observer=AllExceptionCapture(toy,phase=lambda:phase[0],write_complete_failure=sink)
        try:toy.step(.1,0.,stale=False)
        except Injected as error:assert error is toy.error
        else:raise AssertionError('FAILURE_NOT_RETHROWN')
        row=saved[0];assert row['native_status']=='RETURNED'and row['count_after']==1
        assert row['before_state']['qpos']==[0.]and row['immediate_native_state']['qpos']==row['after_state']['qpos']==[1.]
        assert row['original_step_args']==(.1,0.)and row['original_step_kwargs']=={'stale':False}
        assert not row['canonical_row_appended']and not toy.rows
        denied(stage+'_normal_after_failure',lambda:toy.step(.1,0.))
        assert toy.native_calls==1
        family_rows.append(dict(stage=stage,primary_identity_preserved=True,original_rows=0,contact_rows=len(row['contacts_appended'])))
        phase[0]='error_stop';toy.stage=None
        toy.step(0.,0.);assert toy.native_calls==2
    positive.append('seven_source_exposed_families_full_transient_state_original_error_and_missing_rows')
    for stage in ['before_native','inflight_unknown']:
        toy=Toy(stage);saved=[];phase=['normal']
        observer=AllExceptionCapture(toy,phase=lambda:phase[0],write_complete_failure=lambda r:(saved.append(copy.deepcopy(r))or dict(complete_original_failure_capture=True,UNIT_FIXTURE_ONLY=True)))
        try:toy.step(.1,0.)
        except Injected as error:assert error is toy.error
        row=saved[0]
        assert row['native_status']==('NOT_CALLED'if stage=='before_native'else'INFLIGHT_UNKNOWN')
        assert observer.returned==0 and 'immediate_native_state'not in row
        if stage=='inflight_unknown':
            phase[0]='error_stop';denied('unknown_native_blocks_errorstop',lambda:toy.step(0.,0.));assert observer.poisoned
    positive.append('not_called_and_unknown_are_distinct_without_invented_native_return')
    toy=Toy('ctrl');phase=['normal']
    def broken_sink(record):raise Injected('WRITER_FAILURE')
    observer=AllExceptionCapture(toy,phase=lambda:phase[0],write_complete_failure=broken_sink)
    try:toy.step(.1,0.)
    except Injected as error:assert error is toy.error
    assert observer.poisoned and observer.secondary_errors==["Injected('WRITER_FAILURE')"]
    phase[0]='error_stop';denied('writer_fault_blocks_more_native',lambda:toy.step(0.,0.))
    positive.append('writer_failure_secondary_and_original_exception_identity_retained')
    toy=Toy('ctrl');phase=['normal'];observer=AllExceptionCapture(toy,phase=lambda:phase[0],write_complete_failure=lambda r:dict(complete_original_failure_capture=True,UNIT_FIXTURE_ONLY=True))
    try:toy.step(.1,0.)
    except Injected:pass
    phase[0]='error_stop';toy.stage=None
    for _ in range(200):toy.step(0.,0.)
    denied('errorstop_201_refused_before_native',lambda:toy.step(0.,0.));assert toy.native_calls==201
    positive.append('single_errorstop_sequence_cap_without_shortening_its200_steps')
    toy=Toy();phase=['normal'];observer=AllExceptionCapture(toy,phase=lambda:phase[0],write_complete_failure=lambda _:(_ for _ in ()).throw(AssertionError('NO_SUCCESS_SINK')))
    for _ in range(1000):toy.step(.1,0.)
    assert observer.active is None and not observer.failure_receipts and observer.returned==1000 and not hasattr(observer,'records')
    observer.close();denied('closed_observer_blocks_original_step',lambda:toy.step(.1,0.))
    positive.append('1000_successes_no_duplicate_persistent_state_trace')
    cyclic=Injected('cycle');cyclic.__context__=cyclic;denied('exception_cycle_not_truncated_to_complete',lambda:exception_chain(cyclic))
    spec=importlib.util.spec_from_file_location('V2231_unchanged_IO_WriteProxy',R/'experiments/v1436_pathlib_control_rename/bounded_io.py');boundary=importlib.util.module_from_spec(spec);spec.loader.exec_module(boundary)
    quota=QuotaUnitFixture();sink=ReservedFailureSink(quota,output=S,np=None,expected_shapes={k:()for k in ['time','qpos','qvel','ctrl','mocap_pos','mocap_quat']})
    quota.grant={'expired':True};original_grant=copy.deepcopy(quota.grant)
    target=S/'V2231_RAM_ROUTE_NO_FILE_CREATED.npz';stream=io.BytesIO();proxy=boundary.WriteProxy(stream,target,sink)
    denied('expired_normal_write_refused',lambda:proxy.write(b'not-written'));assert stream.getvalue()==b''
    with sink.protected([target]):proxy.write(b'NPZ_BYTES_ROUTE_UNIT_ONLY')
    assert stream.getvalue()==b'NPZ_BYTES_ROUTE_UNIT_ONLY'and quota.grant==original_grant
    assert sink.remaining==TOTAL-2*BLOCK==quota.holds[KEY]
    assert not target.exists()
    denied('protected_path_cannot_reuse_spent_allocation',lambda: sink.protected([target]).__enter__())
    other=S/'V2231_RAM_OVERSIZE_NO_FILE_CREATED.npz';empty=io.BytesIO();proxy2=boundary.WriteProxy(empty,other,sink)
    try:
        with sink.protected([other]):proxy2.write(b'x'*(256*1024))
    except AssertionError:negative.append('reserved_oversize_refused_before_stream_write')
    else:raise AssertionError('OVERSIZED_WRITE_ACCEPTED')
    assert empty.getvalue()==b''and sink.poisoned and quota.grant==original_grant
    positive.append('actual_unchanged_WriteProxy_RAM_stream_uses_preheld_channel_without_normal_grant_reset')
    return dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),scope='IMPLEMENTATION_UNIT_FAULT_INJECTION_RAM_WRITE_ROUTE_NOT_ORIGINAL_RUNTIME_OR_IO_QUALIFICATION',implementation_checks_passed=True,source_exposed_families_unit_matrix=family_rows,positive_properties=positive,negative_cases=negative,quota_object_explicit_unit_fixture_NOT_actual_global_reservation=True,actual_WriteProxy_import_only_no_old_qualification_rerun=True,stream_bytes_in_RAM_only_no_filesystem_fixture_created=True,production_npz_encoder_fsync_readback_path_executed=False,actual_driver_wrapper_binding_full_capacity_replay_auditor_qualified=False,synthetic_positive_never_grants_admission=True,original_modules_Source_vehicle_model_NN_render_physics_replay_scientific_audit=0,formal120_mechanism20_new8_unchanged=True,physical_authorized=False,source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in [C/'observer.py',C/'reserved_sink.py',Path(__file__),C/'PROTOCOL.md',R/'experiments/v1436_pathlib_control_rename/bounded_io.py']})

if __name__=='__main__':
    try:result=check()
    except BaseException as error:result=dict(implementation_checks_passed=False,first_error=repr(error),no_blind_retry=True)
    raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n';assert len(raw)<=4096
    with OUT.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:result[k]for k in ['implementation_checks_passed','first_error']if k in result}))
