"""One bounded unit/saved-contact readout, no original model or step."""
import ast,copy,datetime,gzip,hashlib,json,os,signal,struct,sys
from pathlib import Path
from types import SimpleNamespace
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sys.path.insert(0,str(R))
from observer import ContactExceptionCapture
from contacts import ContactBuffers
from metadata_bits import encode,decode,bits,unbits
OUT=S/'RAW_CONTACT_DIAGNOSTICS_UNIT_AND_SAVED.json'

class Injected(RuntimeError):pass
class Toy:
    def __init__(self,stage='after_check',empty=False):
        rows=[]if empty else[SimpleNamespace(geom1=0,geom2=1,dist=-.0,pos=[0.,1.,-0.])]
        self.d=SimpleNamespace(time=0.,qpos=[0.],qvel=[0.],ctrl=[0.],mocap_pos=[],mocap_quat=[],ncon=len(rows),contact=rows)
        self.catalog=SimpleNamespace(audit=lambda:dict(root_body_id=1,robot_body_ids=[1],geoms=[dict(geom_id=0),dict(geom_id=1)]))
        self.stage=stage;self.count=0;self.rows=[];self.contacts=[];self.native_calls=0;self.error=Injected(stage)
    def native(self):
        self.native_calls+=1;self.d.qpos[0]+=1.;self.d.time+=.01
        if self.stage=='unknown':raise self.error
    def step(self,*args):
        self.native()
        if self.stage=='count_gap':raise self.error
        self.count+=1
        if self.stage=='before_check':raise self.error
        if self.stage=='bad_buffer':self.d.ncon+=1;raise self.error
        self.contacts.append([(v.geom1,v.geom2,'ground_support',v.dist)for v in self.d.contact])
        if self.stage=='after_check':raise self.error
        self.rows.append(dict(original=True))

def execute():
    assert os.sched_getaffinity(0)=={0}and not OUT.exists()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('CONTACT_UNIT120S')));signal.alarm(120)
    matrix=[];negative=[]
    for stage,empty in [('before_check',False),('after_check',False),('after_check',True),('unknown',False),('count_gap',False),('bad_buffer',False)]:
        toy=Toy(stage,empty);phase=['normal'];saved=[]
        def forged_complete(record):
            saved.append(copy.deepcopy(record))
            return dict(complete_available_diagnostics=True,complete_original_failure_capture=True,UNIT_FORGED_COMPLETE_FLAG=True)
        observer=ContactExceptionCapture(toy,phase=lambda:phase[0],write_complete_failure=forged_complete)
        try:toy.step(.1,0.)
        except Injected as error:assert error is toy.error
        else:raise AssertionError('INJECTED_EXCEPTION_MISSING')
        assert observer.poisoned and len(saved)==1 and not toy.rows
        record=saved[0];phase[0]='error_stop'
        try:toy.step(0.,0.)
        except AssertionError:negative.append(stage+('_empty'if empty else'')+'_forged_receipt_cannot_unpoison')
        else:raise AssertionError('NATIVE_CONTINUATION_AFTER_STEP_EXCEPTION')
        assert toy.native_calls==1
        if stage=='unknown':assert record['native_status']=='INFLIGHT_UNKNOWN'and observer.returned==0
        if stage=='count_gap':assert record['native_status']=='RETURNED'and observer.returned==1 and record['count_consistent_with_known_return']is False
        if stage=='bad_buffer':assert record['raw_contact_final']['captured']is False
        if stage=='after_check':
            assert record['final_buffer_matches_original_check_appended_frame']is True
            assert record['raw_contact_final']['known_empty']==empty
        if stage=='before_check':assert record['final_buffer_matches_original_check_appended_frame']is False
        matrix.append(dict(stage=stage,synthetic_empty=empty,native_status=record['native_status'],count_consistent=record['count_consistent_with_known_return'],raw_final_available=record['raw_contact_final']['captured'],matches_original_appended=record['final_buffer_matches_original_check_appended_frame'],sticky_block=True))
    toy=Toy(None);phase=['normal'];observer=ContactExceptionCapture(toy,phase=lambda:phase[0],write_complete_failure=lambda _:(_ for _ in ()).throw(AssertionError('NO_STEP_FAILURE')))
    # Ordinary outer numerical/navigation refusal: no original step exception.
    phase[0]='error_stop'
    for _ in range(200):toy.step(0.,0.)
    assert toy.native_calls==200 and observer.error_stop_calls==200
    try:toy.step(0.,0.)
    except AssertionError:negative.append('ordinary_errorstop201_refused_after_complete200')
    else:raise AssertionError('ERRORSTOP_CAP')
    values=[unbits(v)for v in ['7ff8000000001234','fff8000000005678','7ff0000000000000','fff0000000000000','8000000000000000','0000000000000001']]
    mixed={'literal_tag_collision':{'F64':'not-a-tag'},'tuple':tuple(values),'list':[None,True,2,'text']}
    encoded=encode(mixed);raw=json.dumps(encoded,separators=(',',':'),allow_nan=False).encode();roundtrip=decode(json.loads(raw))
    assert type(roundtrip['tuple'])is tuple and type(roundtrip['list'])is list and roundtrip['literal_tag_collision']==mixed['literal_tag_collision']
    assert [bits(v)for v in roundtrip['tuple']]==[bits(v)for v in values]
    cohorts=[];inputs={}
    for name,expected in [('v2176_sccr_common_plant_component/components/SCCR',201),('v2180_fresh_projection_component/components/PROJ',2316)]:
        p=R/'runs'/name/'actual/physics/CONTACTS.json.gz';b=p.read_bytes();inputs[str(p.relative_to(R))]=hashlib.sha256(b).hexdigest()
        trace=json.loads(gzip.decompress(b));assert len(trace)==expected
        restored=decode(json.loads(json.dumps(encode(trace),separators=(',',':'),allow_nan=False)))
        assert all(len(row)==len(other)and all(a[:3]==c[:3]and bits(a[3])==bits(c[3])for a,c in zip(row,other))for row,other in zip(trace,restored))
        counts={str(n):sum(len(row)==n for row in trace)for n in sorted({len(row)for row in trace})}
        assert max(map(len,trace))==8 and any(len(row)>4 for row in trace)
        cohorts.append(dict(path=str(p.relative_to(R)),frames=len(trace),row_contact_count_histogram=counts,all_saved_tuple_distance_bits_roundtrip=True,positions_absent_not_reconstructed=True,not_new_native_or_audit=True))
    classifier=R/'runtime/mk-mini/experiments/phase_rpccr_p0b76_online_gate_v1/contact_contract.py'
    tree=ast.parse(classifier.read_text());method=next(n for n in ast.walk(tree)if isinstance(n,ast.FunctionDef)and n.name=='classify')
    accessed={n.attr for n in ast.walk(method)if isinstance(n,ast.Attribute)and isinstance(n.value,ast.Name)and n.value.id=='contact'}
    assert accessed=={'geom1','geom2','dist','pos'}
    inputs[str(classifier.relative_to(R))]=hashlib.sha256(classifier.read_bytes()).hexdigest()
    return dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),scope='CONTACT_DIAGNOSTIC_IMPLEMENTATION_UNIT_AND_OLD_SAVED_TUPLE_READOUT_NOT_LIVE_OR_SOURCE_QUALIFICATION',implementation_checks_passed=True,synthetic_matrix=matrix,negative_cases=negative,ordinary_outer_refusal_retains_original200errorstop=True,step_exception_always_blocks_more_native_even_complete_receipt=True,typed_metadata_nonfinite_payload_negativezero_subnormal_and_containers_exact=True,saved_cohorts=cohorts,actual_saved_eight_contacts_disproves_hard_four_contact_bound=True,future_eight_contact_cardinality_bound_proven=False,original_classifier_read_fields=sorted(accessed),complete_raw_positions_available_in_saved_traces=False,normal_original_contact_NPZ_layout_or_V2183_codec_unchanged=True,original_calls_Source_vehicle_model_NN_renderer_physics_replay_scientific_audit=0,production_writer_join_driver_completecapacity_Source_replay_auditor_qualified=False,common120_mechanism20_new8_unchanged=True,physical_authorized=False,input_SHA256=inputs,source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in C.iterdir()if p.suffix in {'.py','.md'}})

if __name__=='__main__':
    try:result=execute()
    except BaseException as error:result=dict(implementation_checks_passed=False,first_error=repr(error),no_blind_retry=True,physical_authorized=False)
    b=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n';assert len(b)<=8192
    with OUT.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:result[k]for k in ['implementation_checks_passed','first_error']if k in result}))
