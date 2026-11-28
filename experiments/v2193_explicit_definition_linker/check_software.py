"""Synthetic seam checks and original-source refusal, not model qualification."""
import datetime,json,os,time
from pathlib import Path
from linker import R,C,sha,prepare_slice,plan_graph,execute_synthetic_only,execute_original
P=R/'runs/v2152_weekend_research_program'
def main():
 assert os.sched_getaffinity(0)=={0};begin=time.monotonic();out=P/'EXPLICIT_LINKER_SOFTWARE.json';assert not out.exists()
 p=C/'synthetic.py';relative=str(p.relative_to(R));h=sha(p)
 base=prepare_slice(relative,h,['Base']);child=prepare_slice(relative,h,['Child']);helpers=prepare_slice(relative,h,['helper','wrapped'])
 assert base['required']=={'GAIN'}and child['required']=={'Base'}and helpers['required']=={'OFFSET'}
 modules={'base':dict(slice=base,bindings={'GAIN':('EXTERNAL','gain')}),'child':dict(slice=child,bindings={'Base':('base','Base')}),'helpers':dict(slice=helpers,bindings={'OFFSET':('EXTERNAL','offset')})}
 objects=execute_synthetic_only(modules,external={'gain':2,'offset':3});assert objects['child']['Child'](4).advance()==7 and objects['helpers']['wrapped'](4)==11
 assert objects['child']['Child'].__mro__[1]is objects['base']['Base']
 negatives=[]
 def deny(name,f):
  try:f()
  except (AssertionError,RuntimeError,KeyError):negatives.append(name)
  else:raise AssertionError('EXPECTED_REFUSAL:'+name)
 deny('source_change',lambda:prepare_slice(relative,'0'*64,['Base']))
 deny('unknown_definition',lambda:prepare_slice(relative,h,['Missing']))
 deny('source_order',lambda:prepare_slice(relative,h,['Child','Base']))
 deny('missing_global',lambda:plan_graph({'x':dict(slice=base,bindings={})},external_names=set()))
 deny('extra_global',lambda:plan_graph({'x':dict(slice=base,bindings={'GAIN':('EXTERNAL','gain'),'X':('EXTERNAL','gain')})},external_names={'gain'}))
 deny('unknown_external',lambda:plan_graph({'x':dict(slice=base,bindings={'GAIN':('EXTERNAL','gain')})},external_names=set()))
 deny('unknown_export',lambda:plan_graph({'x':dict(slice=child,bindings={'Base':('x','Missing')})},external_names=set()))
 deny('dependency_cycle',lambda:plan_graph({'x':dict(slice=child,bindings={'Base':('x','Child')})},external_names=set()))
 originals={}
 for relative,names in [('experiments/v1159_bounded_steering_load/model.py',['rate_law','validate','parameters','Predictor']),('experiments/v1035_signed_timed_input_source/whole_input.py',['checks'])]:
  one=prepare_slice(relative,sha(R/relative),names);originals[relative]=dict(source_sha256=one['source_sha256'],required_globals=sorted(one['required']),node_sha256=one['node_sha256'])
  deny('original_incomplete_namespace:'+relative,lambda one=one:plan_graph({'original':dict(slice=one,bindings={})},external_names=set()))
  bindings={n:('EXTERNAL',n)for n in one['required']};graph={'original':dict(slice=one,bindings=bindings)}
  deny('original_fixture_execution:'+relative,lambda graph=graph,one=one:execute_synthetic_only(graph,external={n:None for n in one['required']}))
 deny('production_always_denied',lambda:execute_original(modules))
 assert time.monotonic()-begin<120
 v=dict(passed=True,created_at=datetime.datetime.now().astimezone().isoformat(),scope='SYNTHETIC_EXPLICIT_LINKER_SEAM_NOT_REAL_ANALYTIC_BINDING',synthetic_inheritance_MRO_and_super_preserved=True,synthetic_shared_function_globals_preserved=True,positive_checks=2,negative_cases=negatives,original_files_parsed_and_syntax_compiled_only=originals,original_definition_class_module_execution_models_FFI_Source_plant_replay_audit=0,complete_actual_binding_graph_qualified=False,production_entry_unconditionally_refuses=True,no_fake_bindings_used_to_execute_originals=True,source_SHA256={str(p.relative_to(R)):sha(p)for p in C.iterdir()if p.is_file()},wall_s=time.monotonic()-begin)
 raw=json.dumps(v,sort_keys=True,separators=(',',':')).encode()+b'\n';assert len(raw)<=8192
 with out.open('xb')as f:f.write(raw)
 print(json.dumps(dict(passed=True,synthetic_positives=2,negatives=len(negatives),original_execution=0,bytes=len(raw))))
if __name__=='__main__':main()
