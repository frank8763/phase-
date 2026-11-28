"""Compiler-only production fragments beyond the three closed V2264 recipes.

No runner, factory initializer, audit, history function or prediction executes.
The factory string edits are interpreted using a tiny literal/string grammar.
"""
import ast,copy,hashlib,importlib.util,json,sys,types
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('V2265_structural_identity',R/'experiments/v2264_derived_runtime_code_binding/code_identity.py');identity=importlib.util.module_from_spec(sp);sp.loader.exec_module(identity)
sha=lambda b:hashlib.sha256(b).hexdigest()
def get(name):
 p=R/name;assert p.is_file()and not p.is_symlink();return p,p.read_bytes()
def fn(raw,name):return next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)and n.name==name)
def expr(n,e):
 if isinstance(n,ast.Constant):return n.value
 if isinstance(n,ast.Name):return e[n.id]
 if isinstance(n,ast.JoinedStr):return ''.join(str(expr(x.value,e))if isinstance(x,ast.FormattedValue)else x.value for x in n.values)
 if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and isinstance(n.func.value,ast.Name)and n.func.value.id=='source'and n.func.attr in {'replace','count'}:
  return getattr(e['source'],n.func.attr)(*[expr(x,e)for x in n.args])
 if isinstance(n,ast.Compare)and len(n.ops)==1 and isinstance(n.ops[0],ast.Eq):return expr(n.left,e)==expr(n.comparators[0],e)
 raise AssertionError('UNREGISTERED_FACTORY_STRING_AST:'+ast.dump(n))
def factory_source(raw,runner,seed):
 f=fn(raw,'initialize');e={'source':runner.decode(),'task_seed':seed};selected=[];edits=0
 names={'gpu_anchor','old','noise_anchor','anchor','reset_anchor'}
 for n in f.body:
  if isinstance(n,ast.Assign)and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
   name=n.targets[0].id
   if name=='reset_gate':break
   if name in names or(name=='source'and isinstance(n.value,ast.Call)and isinstance(n.value.func,ast.Attribute)and n.value.func.attr=='replace'):
    e[name]=expr(n.value,e);selected.append(ast.dump(n,include_attributes=False));edits+=name=='source'
  elif isinstance(n,ast.Assert)and 'source.count'in ast.unparse(n.test):
   assert expr(n.test,e),'FACTORY_EXACT_REWRITE_OCCURRENCE';selected.append(ast.dump(n,include_attributes=False))
 assert edits==5 and len(selected)==15
 return e['source'].encode(),sha(json.dumps(selected,separators=(',',':')).encode())
def build(parent):
 assert parent['compiler_and_guard_checks_passed']and parent['guard_installed']is False
 assert len(parent['recipes'])==3 and parent['compiler_attempts']==2
 rows=copy.deepcopy(parent['recipes']);codes=[];inputs=dict(parent['input_SHA256'])
 def source(name):
  p,raw=get(name);inputs[name]=sha(raw);return p,raw
 def add(role,code,origin,origin_raw,transform,transform_raw,**extra):
  rows.append(dict(role=role,origin=origin,origin_sha256=sha(origin_raw),transform_source=transform,transform_source_sha256=sha(transform_raw),code_sha256=identity.code_sha(code),filename=code.co_filename,body_executed=False,**extra));codes.append(code)
 def compile_(tree,filename):return compile(tree,str(filename),'exec',dont_inherit=True,optimize=sys.flags.optimize)
 registry_name='runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json';_,registry_raw=source(registry_name);registry=json.loads(registry_raw);assert len(registry['tasks'])==12
 seeds=sorted({x['task']['seed']for x in registry['tasks']});assert seeds==[10060001,10060009,10060017]
 factory_name='experiments/v1067_causal_replan_brake_reserve/factory.py';_,factory=source(factory_name);runner_name='current/runner.py';runner_path,runner=source(runner_name)
 for seed in seeds:
  rewritten,rewrite_AST=factory_source(factory,runner,seed);code=compile_(rewritten,runner_path)
  add('factory_runner_seed_'+str(seed),code,runner_name,runner,factory_name,factory,task_seed=seed,registry_sha256=sha(registry_raw),rewrite_count=5,rewrite_prefix_AST_sha256=rewrite_AST,derived_source_sha256=sha(rewritten))
 pin_name='experiments/v1179_frozen_recovery_native/recovery_tools.py';pin_path,pin_raw=source(pin_name);pin=fn(pin_raw,'pin');lifecycle_name='experiments/v1449_route_initializer_binding/lifecycle.py';_,lifecycle=source(lifecycle_name)
 add('initializer_pin_function_module',compile_(ast.Module(body=[pin],type_ignores=[]),pin_path),pin_name,pin_raw,lifecycle_name,lifecycle,original_function_AST_sha256=sha(ast.dump(pin).encode()))
 history_name='experiments/v1180_fresh_recovery_chain/chain_tools.py';history_path,history=source(history_name);history_binding='experiments/v2261_protected_driver_close/history_binding.py';_,history_bind=source(history_binding)
 whole=compile_(history,history_path);selected=[x for x in whole.co_consts if isinstance(x,types.CodeType)and x.co_name=='history_guard'];assert len(selected)==1
 add('history_guard_FunctionType_code',selected[0],history_name,history,history_binding,history_bind,function_type_requires_explicit_checked_constructor=True,closure_empty=selected[0].co_freevars==())
 response_name='experiments/v2261_protected_driver_close/response.py';_,response=source(response_name);rebuild_name='experiments/v1911_dwa_resource_bootstrap_reconstruction/rebuild.py';_,rebuild=source(rebuild_name)
 original=fn(response,'prove');cutoff=next(i for i,n in enumerate(original.body)if isinstance(n,ast.Assign)and any(isinstance(t,ast.Tuple)for t in n.targets));body=copy.deepcopy(original.body[:cutoff]);assert any(isinstance(n,ast.For)for n in body)
 tail=ast.parse('return dict(states=np.asarray(ss), controls=np.asarray(uu), memory=np.asarray(mm), requests=np.asarray(requests, float))').body
 derived=ast.FunctionDef(name='reconstruct',args=original.args,body=body+tail,decorator_list=[]);module=ast.fix_missing_locations(ast.Module(body=[derived],type_ignores=[]))
 assert ast.dump(ast.Module(body=body,type_ignores=[]))==ast.dump(ast.Module(body=original.body[:cutoff],type_ignores=[]))
 add('prediction_recipe_reconstruct_module',compile_(module,'<source-bound-original-DWA-prediction-loop>'),response_name,response,rebuild_name,rebuild,original_prediction_statements=cutoff,original_prediction_loop_AST_exact=True)
 audit_name='experiments/v1195_eight_gib_timed_refuge/audit_refusal.py';_,audit=source(audit_name);generic_name='experiments/v2261_protected_driver_close/generic_audit.py';_,generic=source(generic_name);audit_component_name='experiments/v2261_protected_driver_close/audit_component.py';audit_component_path,_=source(audit_component_name)
 original=fn(audit,'audit');cursor=next(i for i,n in enumerate(original.body)if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='segments'for t in n.targets));assert cursor>10 and 'DIRECT_SEGMENTS.json'in ast.unparse(original.body[cursor]);prefix=copy.deepcopy(original.body[:cursor])
 seam=fn(generic,'generic_ast');return_call=next(n for n in ast.walk(seam)if isinstance(n,ast.Call)and ast.unparse(n.func)=='ast.parse'and isinstance(n.args[0],ast.Constant)and n.args[0].value.startswith('return dict'))
 tail=ast.parse(return_call.args[0].value).body;original.body=prefix+tail;derived=ast.fix_missing_locations(original)
 add('independent_generic_prefix_audit_module',compile_(ast.Module(body=[derived],type_ignores=[]),audit_component_path),audit_name,audit,generic_name,generic,original_audit_prefix_statements=cursor,original_audit_prefix_AST_exact=True)
 assert len(rows)==10 and len(codes)==7 and len({x['code_sha256']for x in rows})==10
 return dict(schema=1,python_version=sys.version,implementation_cache_tag=sys.implementation.cache_tag,compile_optimize=sys.flags.optimize,recipes=rows,input_SHA256=inputs,inherited_V2264_recipes_not_rebuilt=3,new_compiled_production_recipes=7,locked_common_task_count=12,factory_locked_seeds=seeds,full_runtime_closure_qualified=False,guard_installed=False,source_factory_model_DLL_numeric_native_replay_audit_execution=0),codes
