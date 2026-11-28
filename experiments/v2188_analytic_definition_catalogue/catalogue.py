"""Compile-only original definition inventory with explicit global obligations."""
import ast,builtins,hashlib,json,os,symtable,time,datetime,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2]
P=R/'runs/v2152_weekend_research_program'
ROOTS={
 'experiments/v1003_causal_recovery_execution/predictor.py':['Metadata','virtual','virtual_rate','Predictor'],
 'experiments/v1044_curvature_speed_prediction/model.py':['Predictor'],
 'experiments/v1046_retreat_entry_timed_route/whole_input.py':['Predictor'],
 'experiments/rpccr_execution_core/prediction.py':['initial','Predictor'],
 'experiments/v1114_coupled_steering_mode/coupled_model.py':['initial','Predictor'],
 'experiments/v1118_coupled_live_qualification/runtime.py':['initial','Predictor'],
 'experiments/v1159_bounded_steering_load/model.py':['rate_law','validate','parameters','Predictor'],
 'experiments/v993_steering_transient_diagnosis/vehicle_control.py':['inverse_steering','steering','Adapter'],
 'experiments/v958_hold_steering_contract/vehicle_control.py':['Adapter'],
 'experiments/v1035_signed_timed_input_source/signed_control.py':['Adapter'],
 'experiments/rpccr_execution_core/braking_reserve.py':['braking_upper','Adapter'],
 'experiments/v1108_parked_steering_handoff/parked_control.py':['Adapter'],
 'experiments/v1114_coupled_steering_mode/coupled_control.py':['SteeringModeRefusal','Adapter'],
 'experiments/v1035_signed_timed_input_source/whole_input.py':['checks'],
 'experiments/v1922_dwa_five_admission_checked/response.py':['prove'],
 'experiments/v968_rpp_closed_loop_night/corridor_search.py':['Geometry'],
}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def astsha(node):return sha(ast.dump(node,include_attributes=False).encode())
def global_names(table):
 out={s.get_name()for s in table.get_symbols()if s.is_referenced()and s.is_global()}
 for child in table.get_children():out.update(global_names(child))
 return out-set(dir(builtins))
def bindings(tree):
 out={}
 for n in tree.body:
  if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):names=[n.name]
  elif isinstance(n,(ast.Import,ast.ImportFrom)):names=[a.asname or a.name.split('.')[0]for a in n.names]
  elif isinstance(n,(ast.Assign,ast.AnnAssign,ast.AugAssign)):
   targets=n.targets if isinstance(n,ast.Assign)else[n.target];names=[x.id for t in targets for x in ast.walk(t)if isinstance(x,ast.Name)and isinstance(x.ctx,ast.Store)]
  else:continue
  for name in names:out.setdefault(name,[]).append(dict(line=n.lineno,end_line=n.end_lineno,node_type=type(n).__name__,ast_sha256=astsha(n)))
 return out
def one(relative,names):
 p=R/relative;assert p.is_file()and not p.is_symlink();raw=p.read_bytes();tree=ast.parse(raw,filename=str(p));table=symtable.symtable(raw.decode(),str(p),'exec');declarations=bindings(tree);rows=[]
 for name in names:
  choices=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))and n.name==name];assert len(choices)==1
  node=choices[0];tabs=[t for t in table.get_children()if t.get_name()==name and t.get_lineno()==node.lineno];assert len(tabs)==1
  required=global_names(tabs[0]);header=[*node.decorator_list]
  if isinstance(node,ast.ClassDef):header += [*node.bases,*[k.value for k in node.keywords]]
  else:header += [*node.args.defaults,*[v for v in node.args.kw_defaults if v is not None]]
  required.update(n.id for h in header for n in ast.walk(h)if isinstance(n,ast.Name)and isinstance(n.ctx,ast.Load)and n.id not in dir(builtins))
  # Compile preserves source filename/class cell semantics; object is never exec'd.
  compile(ast.Module(body=[node],type_ignores=[]),str(p),'exec')
  rows.append(dict(name=name,kind=type(node).__name__,line=node.lineno,end_line=node.end_lineno,ast_sha256=astsha(node),required_globals=sorted(required),names_without_module_level_declaration=sorted(g for g in required if g not in declarations)))
 required_all=set(g for row in rows for g in row['required_globals'])
 return dict(path=relative,file_sha256=sha(raw),definitions=rows,original_global_declaration_table={g:declarations.get(g,[])for g in sorted(required_all)},all_required_global_bindings_executed=False)
def main():
 assert os.sched_getaffinity(0)=={0};begin=time.monotonic();out=P/'ANALYTIC_DEFINITION_CATALOGUE.json';assert not out.exists()
 pre=json.loads((P/'ANALYTIC_SLICE_PRECHARGE.json').read_text());assert pre['new_metadata_maximum_allocated']==32768
 rows=[one(p,n)for p,n in ROOTS.items()];assert time.monotonic()-begin<120
 v=dict(scope='ORIGINAL_DEFINITION_AST_GLOBAL_CATALOGUE_SYNTAX_ONLY',created_at=datetime.datetime.now().astimezone().isoformat(),files=len(rows),definitions=sum(len(r['definitions'])for r in rows),rows=rows,compiler_executed_model_code=False,legacy_module_imports_class_constructors_models_FFI_physics_Source=0,complete_function_global_data_alias_MRO_closure_proven=False,unresolved_transitive_bases_and_parameter_paths_remain=True,namespace_substitution_or_fake_bindings_used=False,closed_V2185_retry=False,formal120_mechanism20_new8_unchanged=True,preparation_first_failure_path='runs/v2152_weekend_research_program/ANALYTIC_SLICE_FIRST_FAILURE.json',binding_witnesses_deduplicated_by_module_name_only=True,source_SHA256={str(p.relative_to(R)):sha(p.read_bytes())for p in [Path(__file__),Path(__file__).with_name('PROTOCOL.md'),Path(__file__).with_name('catalogue_v1_repeated_declarations.py')]})
 # Keep all declaration witnesses by hash; never store duplicate original bodies.
 raw=json.dumps(v,sort_keys=True,separators=(',',':')).encode()+b'\n';assert len(raw)<=24576,'CATALOGUE24KIB_SERIALIZED_CAP'
 with out.open('xb')as f:f.write(raw)
 a=sum(int(subprocess.check_output(['du','-sx','-B1',str(R/n)]).split()[0])for n in ['runs/v2152_weekend_research_program','runs/v2181_combined_close_reservation']);assert a<=2097152
 print(json.dumps(dict(files=v['files'],definitions=v['definitions'],bytes=len(raw),complete_closure=False,model_executions=0,parent_allocated=a)))
if __name__=='__main__':main()
