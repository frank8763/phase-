"""Original-driver AST recovery and control-gate tests; no driver execution."""
import ast,datetime,hashlib,json,os,re,signal,sys
from pathlib import Path
from types import SimpleNamespace
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sys.path.insert(0,str(R))
from driver_binding import RecordingGate,KEY,TOTAL
OUT=S/'GUARDED_DRIVER_SOURCE_AND_GATE.json'

class Injected(RuntimeError):pass
class QuotaFixture:
    def __init__(self):self.output=S;self.grant=None;self.holds={};self.hold_calls=0;self.releases=0
    def hold(self,k,n):assert k not in self.holds;self.holds[k]=n;self.hold_calls+=1
    def retire_grant(self):self.grant=None
    def release(self,k):del self.holds[k];self.releases+=1
    def charge_write(self,*args):raise Injected('NO_IO_IN_CONTROL_TEST')
class VehicleFixture:
    def __init__(self):self.d=object();self.count=0;self.rows=[];self.raw_calls=0
    def native(self,model,data):self.raw_calls+=1;return 'raw'
    def step(self,*args):self.native('model',self.d);self.count+=1;self.rows.append(dict(original=True))
class RecorderFixture:
    def __init__(self,v,*,phase,write_complete_failure):
        self.v=v;self.old_step=v.step;self.old_native=v.native;self.active=None;self.poisoned=False;self.closed=False;self.failure_receipts=[];self.fail_after_return=False
        v.native=self.native;v.step=self.step
    def native(self,*args):
        answer=self.old_native(*args)
        if self.fail_after_return:self.poisoned=True;raise Injected('OBSERVER_AFTER_RAW_RETURN')
        return answer
    def step(self,*args):
        self.active={}
        try:return self.old_step(*args)
        finally:self.active=None
    def close(self):assert self.active is None;self.closed=True
    def summary(self):return dict(UNIT_ONLY=True,poisoned=self.poisoned)

def execute():
    assert os.sched_getaffinity(0)=={0}and not OUT.exists()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('DRIVER_GATE120S')));signal.alarm(120)
    original=R/'experiments/v2151_psf_wrapper_identity_binding/driver.py';candidate=C/'driver.py'
    raw=candidate.read_text();compile(raw,str(candidate),'exec');restored=[];blocks=[];skip=None
    rewrites=dict(NATIVE_REFERENCES='native=v.native;step=v.step',MONITOR="assert v.count==before+1;old.previous.body_gate(binding['packet'](v))",ERRORSTOP_CONDITION="if result['first_error']and not inside and v.count<=limits['maximum_actual_native']-200 and remaining(window)>1000:",NPLUS1_CONDITION='if initial is not None:')
    for line in raw.splitlines(True):
        m=re.match(r'^(\s*)# V2235 BEGIN (\w+)\s*$',line)
        if m:
            assert skip is None;skip=m.group(2);blocks.append(skip)
            if skip in rewrites:restored.append(m.group(1)+rewrites[skip]+'\n')
            continue
        m=re.match(r'^\s*# V2235 END (\w+)\s*$',line)
        if m:assert skip==m.group(1);skip=None;continue
        if skip is None:restored.append(line)
    assert skip is None and len(blocks)==14
    recovered=''.join(restored);assert recovered.count('io.OutputBoundary(out,gate.charge)')==2
    recovered=recovered.replace('io.OutputBoundary(out,gate.charge)','io.OutputBoundary(out,quota.charge_write)')
    old_ast=ast.dump(ast.parse(original.read_text()),include_attributes=False)
    assert ast.dump(ast.parse(recovered),include_attributes=False)==old_ast,'ORIGINAL_DRIVER_AST_NOT_RECOVERED'
    tree=ast.parse(raw);assert isinstance(tree.body[1],ast.Raise),'MODULE_MUST_DENY_BEFORE_IMPORT'
    assert 'len(v.rows)==actual' in raw and 'canonical_nplus1_omitted_due_gap_or_unknown'in raw
    denied=[]
    def refuse(label,fn):
        try:fn()
        except(AssertionError,RuntimeError):denied.append(label)
        else:raise AssertionError('UNEXPECTED_ACCEPT:'+label)
    initial={k:SimpleNamespace(shape=()if k=='time'else(1,))for k in ['time','qpos','qvel','ctrl','mocap_pos','mocap_quat']}
    q=QuotaFixture();gate=RecordingGate(q,S);v=VehicleFixture();gate.capture_vehicle(v)
    refuse('bootstrap_step',lambda:v.step(0.,0.));refuse('bootstrap_native',lambda:v.native('model',v.d));assert v.raw_calls==0
    actual=[0];replay=[0]
    def counted(model,data):
        answer=gate.original_native(model,data)
        if data is v.d:actual[0]+=1
        else:replay[0]+=1
        return answer
    q.grant={'initializer_fixture':True}
    gate.attach_initial(None,initial,counted,lambda:'normal',recorder_type=RecorderFixture)
    assert q.hold_calls==1 and q.releases==0 and q.holds[KEY]==TOTAL
    gate.before_actual();v.step(.1,0.);assert actual==[1]and v.count==1and len(v.rows)==1
    gate.seal_actual();assert q.releases==1and KEY not in q.holds
    refuse('sealed_actual_step',lambda:v.step(0.,0.));refuse('sealed_actual_native',lambda:v.native('model',v.d))
    gate.allow_original_replay(counted,actual[0]);fresh=object();v.native('model',fresh);assert actual==[1]and replay==[1]
    refuse('replay_actual_data',lambda:v.native('model',v.d))
    q2=QuotaFixture();g2=RecordingGate(q2,S);v2=VehicleFixture();g2.capture_vehicle(v2);known=[0]
    def counted2(model,data):answer=g2.original_native(model,data);known[0]+=1;return answer
    g2.attach_initial(None,initial,counted2,lambda:'normal',recorder_type=RecorderFixture);g2.recorder.fail_after_return=True
    try:v2.step(.1,0.)
    except Injected:pass
    else:raise AssertionError('OBSERVER_FAULT_MISSING')
    assert known==[1]and v2.count==0 and not v2.rows and not g2.can_error_stop()
    refuse('poison_actual_before_more_native',g2.before_actual)
    g2.seal_actual();refuse('canonical_gap_cannot_enter_original_replay',lambda:g2.allow_original_replay(counted2,known[0]))
    q3=QuotaFixture();g3=RecordingGate(q3,S);v3=VehicleFixture();g3.capture_vehicle(v3)
    def failed_attachment(*args,**kwargs):raise Injected('ATTACHMENT_FAILED')
    try:g3.attach_initial(None,initial,lambda *_:None,lambda:'normal',recorder_type=failed_attachment)
    except Injected:pass
    else:raise AssertionError('ATTACHMENT_FAULT_MISSING')
    assert not g3.can_error_stop()and not g3.attached and g3.sealed
    refuse('failed_attachment_step',lambda:v3.step(0.,0.));refuse('failed_attachment_native',lambda:v3.native('model',v3.d));assert v3.raw_calls==0
    g3.seal_actual()
    return dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),scope='DORMANT_ORIGINAL_DRIVER_SOURCE_INTEGRATION_AND_CONTROL_GATE_UNIT_NOT_RUNTIME',checks_passed=True,declared_insertions=blocks,erasure_and_four_evidence_rewrites_restore_entire_original_driver_AST=True,original_driver_AST_sha256=hashlib.sha256(old_ast.encode()).hexdigest(),module_level_denial_before_import=True,preheld_token_adopted_without_release_or_rehold=True,raw_native_return_counted_before_observer_operations=True,bootstrap_and_attach_failure_no_exposed_native_escape=True,replay_cannot_step_actual_data=True,gapped_or_unknown_canonical_nplus1_not_emitted=True,negative_cases=denied,quota_vehicle_recorder_are_explicit_unit_fixtures=True,original_driver_module_or_execute_called=False,original_Source_model_vehicle_factory_NN_renderer_physics_replay_scientific_audit=0,live_context_source_dependency_capacity_and_independent_replay_auditor_qualified=False,common120_mechanism20_new8_unchanged=True,physical_authorized=False,source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in [original,*[p for p in C.iterdir()if p.suffix in {'.py','.md'}]]})

if __name__=='__main__':
    try:result=execute()
    except BaseException as error:result=dict(checks_passed=False,first_error=repr(error),no_blind_retry=True,physical_authorized=False)
    raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n';assert len(raw)<=8192
    with OUT.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:result[k]for k in ['checks_passed','first_error']if k in result}))
