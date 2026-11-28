"""One control-only finite cadence test and exact declared AST source erasure."""
import ast,hashlib,json,os,signal,time
from pathlib import Path
from cadence import FrameCadence
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tree(s):return ast.dump(ast.parse(s),include_attributes=False)

def run():
    assert os.sched_getaffinity(0)=={0};signal.alarm(120)
    out=S/'CONTINUOUS_DEPTH_SOURCE.json';assert not out.exists()
    original=R/'experiments/v2176_sccr_common_plant_component/depth.py'
    old=original.read_text();new=(C/'depth.py').read_text()
    restored=new.replace('from experiments.v2237_continuous_depth_source.cadence import FrameCadence\nCODE=Path(__file__).resolve().parent\n','')
    restored=restored.replace('def __init__(self,v,np,save,quota,source,out,*,maximum_frames):\n  self.cadence=FrameCadence(maximum_frames)','def __init__(self,v,np,save,quota,source,out):')
    restored=restored.replace("CODE/'depth.py'","C/'depth.py'")
    restored=restored.replace(' def capture(self,receipt):\n  with self.cadence.frame(self.v.count):\n   return self._capture(receipt)\n def _capture(self,receipt):\n  np=self.np;v=self.v;k=v.count;assert self.cadence.active==k and k>self.last',' def capture(self,receipt):\n  np=self.np;v=self.v;k=v.count;assert k in [0,5,10]and k>self.last')
    assert tree(restored)==tree(old),'UNDECLARED_CAMERA_SAMPLER_CHANGE'
    producer=R/'experiments/v2223_common_union_producer/union_sampler.py'
    source=(C/'union_sampler.py').read_text()
    assert isinstance(ast.parse(source).body[1],ast.Raise),'PRODUCER_MUST_DENY_BEFORE_IMPORTS'
    restored=source.replace("raise RuntimeError('UNQUALIFIED_CONTINUOUS_UNION_SOURCE_CONTEXT_CAPACITY_AND_AUDIT')\n",'')
    restored=restored.replace("load('union_continuous_original_depth24',Path(__file__).resolve().parent/'depth.py').Sampler(v,np,save,quota,source,out,maximum_frames=self.maximum_frames)","load('union_exact_original_depth24',C/'depth.py').Sampler(v,np,save,quota,source,out)")
    assert tree(restored)==tree(producer.read_text()),'UNDECLARED_UNION_CHANGE'
    cadence=FrameCadence(12001)
    for k in range(0,60001,5):
        with cadence.frame(k):assert cadence.active==k
    assert cadence.frames==cadence.attempts==12001 and cadence.last==60000 and not cadence.poisoned
    rejected=[]
    def fail(name,fn):
        try:fn()
        except (AssertionError,RuntimeError,ValueError):rejected.append(name)
        else:raise AssertionError('NEGATIVE_ACCEPTED:'+name)
    def enter(c,k):
        with c.frame(k):pass
    fail('past_maximum',lambda:enter(cadence,60005));assert cadence.poisoned
    for label,initial,tick in [('nonzero_initial',False,5),('duplicate',True,0),('skipped',True,10),('wrong_type',False,False),('negative',False,-5)]:
        c=FrameCadence(4)
        if initial:enter(c,0)
        fail(label,lambda:enter(c,tick));assert c.poisoned
        fail(label+'_retry_blocked',lambda:enter(c,5 if initial else 0))
    c=FrameCadence(4)
    def broken():
        with c.frame(0):raise ValueError('SYNTHETIC_FRAME_SAVE_ERROR')
    fail('failed_capture',broken);assert c.frames==0 and c.attempts==1 and c.last==-5 and c.poisoned
    fail('failed_capture_retry',lambda:enter(c,0))
    c=FrameCadence(4)
    def nested():
        with c.frame(0):
            try:enter(c,0)
            except RuntimeError:pass
    fail('swallowed_nested_call',nested);assert c.poisoned and c.frames==0
    for value in [0,12002,True]:fail('invalid_maximum_'+str(value),lambda:FrameCadence(value))
    # These computations quantify uncompressed raw-frame payload only. They
    # grant no compression credit or actual storage admission.
    result=dict(checks_passed=True,source_contradiction_old_sampler_allowed_ticks=[0,5,10],prospective_union_fourth_tick=15,contradiction_is_static_not_observed_runtime_failure=True,
        sampler_complete_original_AST_after_declared_erasure=True,producer_complete_original_AST_after_declared_erasure=True,new_producer_denies_before_all_imports=True,
        cadence_control_frames=12001,cadence_control_endpoint_native=60000,negative_count=len(rejected),negative_labels=rejected,
        original_sampler_renderer_extractor_policy_model_Source_physics_replay_scientific_audit_calls=0,
        raw64x64_frame_payload_bytes_float32_12001=64*64*4*12001,raw64x64_frame_payload_bytes_float64_12001=64*64*8*12001,
        payload_only_excludes_headers_normal_capture_exception_hold_and_replay=True,complete_capacity_or_live_camera_qualified=False,formal_remaining=48,physical_authorized=False,new_global_credit=0,
        source_SHA256={str(p.relative_to(R)):sha(p)for p in C.iterdir()if p.suffix in('.py','.md')},input_SHA256={str(p.relative_to(R)):sha(p)for p in [original,producer]},created_unix=time.time())
    raw=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(raw)<8192
    with out.open('xb')as f:f.write(raw)
    print(json.dumps(dict(checks_passed=True,control_frames=12001,negatives=len(rejected),no_renderer_or_original_execution=True)))
if __name__=='__main__':run()
