"""Actual upstream hierarchy and data ownership, source text only."""
import ast,datetime,hashlib,json,os,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];P=R/'runs/v2152_weekend_research_program'
# id,path,class,parent-id,exact original base expression
CLASSES=[
 ('p1003','experiments/v1003_causal_recovery_execution/predictor.py','Predictor',None,None),
 ('p1044','experiments/v1044_curvature_speed_prediction/model.py','Predictor','p1003','base.Predictor'),
 ('p1046','experiments/v1046_retreat_entry_timed_route/whole_input.py','Predictor','p1044','forward.Predictor'),
 ('pcore','experiments/rpccr_execution_core/prediction.py','Predictor','p1046','Legacy'),
 ('p1114','experiments/v1114_coupled_steering_mode/coupled_model.py','Predictor','pcore','Original'),
 ('p1118','experiments/v1118_coupled_live_qualification/runtime.py','Predictor','p1114','QualifiedPredictor'),
 ('p1159','experiments/v1159_bounded_steering_load/model.py','Predictor','p1118','Original'),
 ('a856','experiments/v856_nav2_foundation/vehicle_control.py','Adapter',None,None),
 ('a949','experiments/v949_steering_handoff/vehicle_control.py','Adapter','a856','old.Adapter'),
 ('a958','experiments/v958_hold_steering_contract/vehicle_control.py','Adapter','a949','base.Adapter'),
 ('a993','experiments/v993_steering_transient_diagnosis/vehicle_control.py','Adapter','a958','base.Adapter'),
 ('a1035','experiments/v1035_signed_timed_input_source/signed_control.py','Adapter','a993','base.Adapter'),
 ('abrake','experiments/rpccr_execution_core/braking_reserve.py','Adapter','a1035','signed.Adapter'),
 ('apark','experiments/v1108_parked_steering_handoff/parked_control.py','Adapter','abrake','Original'),
 ('a1114','experiments/v1114_coupled_steering_mode/coupled_control.py','Adapter','apark','Legacy'),
]
DATA=[
 'experiments/v1044_curvature_speed_prediction/PARAMETERS.json',
 'experiments/v1159_bounded_steering_load/PARAMETERS.json',
 'experiments/v1114_coupled_steering_mode/COUPLING.json',
 'experiments/v1079_dual_steering_qualification/PARAMETERS.json',
 'experiments/v1078_saved_ns_retimed/PARAMETERS.json',
 'experiments/v1081_transient_speed_guard/PARAMETERS.json',
]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def sig(n):return hashlib.sha256(ast.dump(n,include_attributes=False).encode()).hexdigest()
def node(path,name,kind):
 p=R/path;tree=ast.parse(p.read_text());nodes=[n for n in tree.body if isinstance(n,kind)and n.name==name];assert len(nodes)==1;return nodes[0]
def main():
 assert os.sched_getaffinity(0)=={0};begin=time.monotonic();out=P/'ORIGINAL_BINDING_GRAPH_DRAFT.json';assert not out.exists()
 rows=[];ids={r[0]for r in CLASSES}
 for key,path,name,parent,base in CLASSES:
  n=node(path,name,ast.ClassDef);actual=[ast.unparse(b)for b in n.bases];assert actual==([]if base is None else[base]);assert parent is None or parent in ids
  rows.append(dict(id=key,path=path,class_name=name,parent=parent,base_expression=base,file_sha256=sha(R/path),class_ast_sha256=sig(n),line=n.lineno,end_line=n.end_lineno))
 def chain(key):
  result=[]
  while key is not None:
   assert key not in result;result.append(key);key=next(r['parent']for r in rows if r['id']==key)
  return result
 assert chain('p1159')==['p1159','p1118','p1114','pcore','p1046','p1044','p1003']
 assert chain('a1114')==['a1114','apark','abrake','a1035','a993','a958','a949','a856']
 replacements=[]
 for key in ['p1003','p1046','pcore','p1114']:
  r=next(r for r in rows if r['id']==key);cl=node(r['path'],r['class_name'],ast.ClassDef)
  init=next(n for n in cl.body if isinstance(n,ast.FunctionDef)and n.name=='__init__')
  matches=[n for n in ast.walk(init)if isinstance(n,ast.Assign)and any('self.adapter'in ast.unparse(t)for t in n.targets)]
  assert matches;replacements.append(dict(predictor=key,constructor_ast_sha256=sig(init),assignments=[dict(line=n.lineno,statement=ast.unparse(n))for n in matches]))
 base=node('experiments/v856_nav2_foundation/vehicle_control.py','Adapter',ast.ClassDef);imports=[n for n in ast.walk(base)if isinstance(n,(ast.Import,ast.ImportFrom))]
 assert len(imports)==1 and isinstance(imports[0],ast.ImportFrom)and imports[0].module=='actuator_commands'
 data={n:json.loads((R/n).read_text())for n in DATA};assert all((R/n).stat().st_size<2097152 for n in DATA)
 b=data[DATA[0]];load=data[DATA[1]];assert load['coefficients'][:2]==b['steering_discrete']and load['smooth_width_rad']==.015
 initial=[]
 for path in ['experiments/v1023_dense_input_route/whole_input.py','experiments/rpccr_execution_core/prediction.py','experiments/v1114_coupled_steering_mode/coupled_model.py','experiments/v1118_coupled_live_qualification/runtime.py']:
  n=node(path,'initial',ast.FunctionDef);initial.append(dict(path=path,file_sha256=sha(R/path),initial_ast_sha256=sig(n),line=n.lineno,end_line=n.end_lineno))
 assert time.monotonic()-begin<120
 v=dict(created_at=datetime.datetime.now().astimezone().isoformat(),scope='REAL_SOURCE_HIERARCHY_AND_PARAMETER_GRAPH_DRAFT_NOT_EXECUTED_MRO',classes=rows,predictor_parent_chain=chain('p1159'),adapter_parent_chain=chain('a1114'),dynamic_adapter_replacements=replacements,measured_initializer_chain=initial,parameter_files_sha256={n:sha(R/n)for n in DATA},base_parameters_owner=DATA[0],steering_load_parameters_owner=DATA[1],coupling_gain_owner=DATA[2],original_steering_coefficients_and_sigma_JSON_comparison=True,dormant_constructor_import=dict(path='experiments/v856_nav2_foundation/vehicle_control.py',line=imports[0].lineno,statement=ast.unparse(imports[0]),existing_V2193_no_import_policy_refuses=True,removal_or_execution_authorized=False),complete_runtime_data_global_attribute_alias_MRO_proven=False,original_definition_module_class_Predictor_Allocator_geometry_FFI_Source_plant_replay_audit_execution=0,formal120_mechanism20_new8_unchanged=True,remaining=['Exact original module views and all attribute dependencies','Constructor-local import reachability and deny-before-import design','Geometry helper/constant closure and measured initializer aliases','Parameter read ownership and runtime field preservation','Actual source/remote/CPU2 once authority'],source_sha256=sha(Path(__file__)))
 raw=json.dumps(v,sort_keys=True,separators=(',',':')).encode()+b'\n';assert len(raw)<=16384
 with out.open('xb')as f:f.write(raw)
 print(json.dumps(dict(classes=len(rows),predictor_layers=7,adapter_layers=8,parameter_files=6,initializers=4,bytes=len(raw),original_execution=0,complete_binding=False)))
if __name__=='__main__':main()
