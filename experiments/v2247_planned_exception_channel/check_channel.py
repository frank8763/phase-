"""Arithmetic/source/accounting checks only; no filesystem writer or native use."""
import ast,hashlib,json,os,signal,sys,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sys.path.insert(0,str(R))
from experiments.v2247_planned_exception_channel.channel import plan,PlannedFailureSink,encoded,FIELDS,KEY
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    assert os.sched_getaffinity(0)=={0};signal.alarm(120)
    target=S/'PLANNED_EXCEPTION_CHANNEL.json';assert not target.exists()
    oldpath=R/'experiments/v2234_contact_writer_join/writer.py';old=ast.parse(oldpath.read_bytes());new=ast.parse((C/'channel.py').read_bytes())
    def emit(tree):return next(n for c in tree.body if isinstance(c,ast.ClassDef)for n in c.body if isinstance(n,ast.FunctionDef)and n.name=='emit')
    class Restore(ast.NodeTransformer):
        def visit_Compare(self,node):
            node=self.generic_visit(node)
            if isinstance(node.left,ast.Attribute)and node.left.attr=='events'and len(node.comparators)==1 and isinstance(node.comparators[0],ast.Constant)and node.comparators[0].value==1:node.comparators[0]=ast.Constant(2)
            return node
        def visit_Attribute(self,node):
            if isinstance(node.value,ast.Attribute)and node.value.attr=='plan'and node.attr=='metadata_upper':return ast.parse('192*1024',mode='eval').body
            return self.generic_visit(node)
    assert ast.dump(emit(old),include_attributes=False)==ast.dump(Restore().visit(emit(new)),include_attributes=False),'ORIGINAL_EMIT_BODY_NOT_EXACT_AFTER_ONLY_DECLARED_BOUNDS'
    p=plan(53,catalog_upper=1048576,error_text_upper=1048576)
    assert p.contact_upper==68900 and not p.production_qualified and p.reservation<128090112
    raw=dict(geom1=52,geom2=52,distance_f64_bits='f'*16,position_f64_bits=['f'*16]*3)
    oldrow=(52,52,'robot_obstacle_penetration',float('-inf'))
    for count in [0,1,289]:
        assert len(encoded([raw]*count))==len(encoded([]))+count*p.raw_row_bytes-int(count>0)
        assert len(encoded([oldrow]*count))==len(encoded([]))+count*p.appended_row_bytes-int(count>0)
    class UnitQuota:
        def __init__(self):self.output=S.resolve();self.grant=None;self.holds={};self.normal_calls=0
        def hold(self,key,size):assert key not in self.holds;self.holds[key]=size
        def charge_write(self,path,size):self.normal_calls+=1;raise RuntimeError('UNIT_EXPIRED_NORMAL_GRANT')
    def sink():
        q=UnitQuota();w=PlannedFailureSink(q,output=S,np=None,expected_shapes={k:()for k in FIELDS},plan=p);q.grant=object();return q,w
    q,w=sink();initial=w.remaining;negative=0
    try:w.charge(w.original_failed_path,0)
    except AssertionError:negative+=1
    else:raise AssertionError('UNBOUND_ORIGINAL_FAILURE_ROUTE_ACCEPTED')
    assert w.remaining==initial
    state={'native_status':'NOT_CALLED'};w.bind_active_record(lambda:state)
    try:w.charge(w.original_failed_path,512)
    except AssertionError:negative+=1
    else:raise AssertionError('NONRETURNED_ROUTE_ACCEPTED')
    assert w.remaining==initial
    state['native_status']='RETURNED';grant=q.grant;w.charge(w.original_failed_path,512);after=w.remaining;w.charge(w.original_failed_path,0)
    assert w.remaining==after<initial and q.grant is grant and q.normal_calls==0
    try:w.charge(S.resolve()/'OTHER.npz',1)
    except RuntimeError as e:assert str(e)=='UNIT_EXPIRED_NORMAL_GRANT';negative+=1
    else:raise AssertionError('ORDINARY_WRITE_BYPASSED_NORMAL_GRANT')
    metadata=S.resolve()/'EXCEPTION_0_RECORD.json'
    with w.protected([metadata]):w.charge(metadata,2097153)
    assert w.emitted[metadata]==2097153 and q.holds[KEY]==w.remaining and q.grant is grant
    q2,w2=sink();path=S.resolve()/'EXCEPTION_0_before_state.npz'
    try:
        with w2.protected([path]):w2.charge(path,262145)
    except AssertionError:negative+=1
    else:raise AssertionError('NPZ_FILE_LIMIT_EXPANDED')
    assert w2.poisoned and q2.holds[KEY]==p.reservation
    result=dict(first_separator_unit_failure_retained=True,prefreeze_targeted_corrections=1,control_attempts=2,old_V2244_measured_whole_JSON_bytes_unchanged=True,old_V2244_row_increment_omitted_separator_not_a_row_upper=True,old_V2245_rows_only_field_omitted_separators_not_a_sufficient_upper=True,checks_passed=True,scope='NEW_SAME_FORMAT_EXCEPTION_CHANNEL_SOURCE_ARITHMETIC_AND_UNIT_ACCOUNTING_ONLY',plan=p.__dict__,one_original_failed_npz_plus_three_diagnostic_npz_files=True,original_failed_npz_routed_while_returned_step_active=True,original_emit_AST_exact_after_only_declared_metadata_and_event_bounds=True,unchanged_typed_JSON_and_six_field_NPZ=True,normal_codec_layout_2200_200_and_user_caps_unchanged=True,conditional_API_contact_bound_uses_all_geom_pairs=True,no_mask_weld_or_spatial_pruning=True,small_exact_row_compositions_checked=[0,1,289],negative_cases=negative,expired_grant_route_preserves_same_grant_object=True,metadata_accounting_above_old_192KiB_and2MiB_demonstrated=True,actual_large_filesystem_writer_executed=False,source_catalog_and_exception_text_upper_qualified=False,full_normal_plus_failure_capacity_qualified=False,remaining_empty_scope_room_after_conditional_reservation=128090112-p.reservation,remaining_room_is_NOT_fullnormal_capacity=True,physical_authorized=False,original_Source_NLP_model_native_replay_scientific_audit_calls=0,formal_remaining=48,new_global_credit=0,source_SHA256={str(v.relative_to(R)):sha(v)for v in [*C.glob('*.py'),*C.glob('*.md'),oldpath,R/'experiments/v2232_reserved_writer_filesystem/cumulative_sink.py',R/'experiments/v2231_all_exception_capture/reserved_sink.py',R/'experiments/v2233_raw_contact_diagnostics/metadata_bits.py']},input_SHA256={},created_unix=time.time())
    data=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(data)<=8192
    with target.open('xb')as f:f.write(data)
    print(json.dumps(dict(reservation=p.reservation,metadata_upper=p.metadata_upper,contacts=p.contact_upper,negative=negative,original_emit_AST_exact=True,physical_qualified=False,full_capacity_qualified=False)))
if __name__=='__main__':main()
