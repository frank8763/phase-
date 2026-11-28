"""Source-only driver join and one namespace-specific compiler check."""
import ast,hashlib,importlib.util,json,os,sys,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;OLD=R/'experiments/v2261_protected_driver_close'
def tree(p):return ast.parse(p.read_bytes())
def norm(t):return t.replace('v2266_driver_exec_guard_join','v2261_protected_driver_close').replace('V2266_','V2261_')
def main():
 assert os.sched_getaffinity(0)=={0};start=time.monotonic();parent=json.loads(sys.argv[1]);sys.path[:0]=[str(C),str(R)]
 files=sorted(C.glob('*.py'))
 for p in files:compile(p.read_bytes(),str(p),'exec')
 assert ast.dump(ast.parse(norm((C/'driver.py').read_text())))==ast.dump(tree(OLD/'driver.py'))
 assert isinstance(tree(C/'driver.py').body[1],ast.Raise)
 ctx=ast.parse(norm((C/'context.py').read_text()));ctx.body=[n for n in ctx.body if not(isinstance(n,ast.Assign)and any(isinstance(x,ast.Name)and x.id=='ACTIVE_EXEC_GUARD'for x in n.targets))]
 fn=next(n for n in ctx.body if isinstance(n,ast.FunctionDef)and n.name=='load');fn.body=[n for n in fn.body if not(isinstance(n,ast.If)and ast.unparse(n.test)=='ACTIVE_EXEC_GUARD is not None')]
 assert ast.dump(ctx)==ast.dump(tree(OLD/'context.py'))
 entry=tree(C/'entry.py');rebuilt=[]
 for n in entry.body:
  if isinstance(n,ast.Assign)and isinstance(n.targets[0],ast.Tuple)and ast.unparse(n.targets[0])=='(authority, window, source)':rebuilt.append(ast.Expr(value=n.value));continue
  if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id in {'session','lease'}for t in n.targets):continue
  if isinstance(n,ast.Try):
   assert len(n.finalbody)==1 and ast.unparse(n.finalbody[0])=='session.restore(lease, context)';rebuilt.extend(n.body)
  else:rebuilt.append(n)
 assert ast.dump(ast.Module(body=rebuilt,type_ignores=[]))==ast.dump(tree(OLD/'entry.py'))
 old_history=tree(OLD/'history_binding.py');h=tree(C/'history_binding.py');h.body=[n for n in h.body if not(isinstance(n,ast.ImportFrom)and n.module=='context')]
 original_fn=next(n for n in old_history.body if isinstance(n,ast.FunctionDef)and n.name=='install');original_assignment=next(n for n in original_fn.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='function'for t in n.targets))
 new_fn=next(n for n in h.body if isinstance(n,ast.FunctionDef)and n.name=='install');body=[]
 for n in new_fn.body:
  if isinstance(n,ast.Assert)and 'ACTIVE_EXEC_GUARD'in ast.unparse(n.test):continue
  if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='function'for t in n.targets):body.append(original_assignment)
  else:body.append(n)
 new_fn.body=body;assert ast.dump(h)==ast.dump(old_history)
 unchanged=[];changed={'context.py','driver.py','entry.py','history_binding.py','inspect_join.py','deliver.py','source_session.py','recipe_namespace.py','exec_guard.py','code_identity.py'}
 for p in files:
  if p.name not in changed:assert p.read_bytes()==(OLD/p.name).read_bytes();unchanged.append(p.name)
 source_session=(C/'source_session.py').read_text()
 assert 'synthetic_only' in source_session and 'dummy_only'in source_session and 'QUALIFIED_ORIGINAL_PLANT_PREREQUISITE'in source_session
 sp=importlib.util.spec_from_file_location('context',C/'context.py');context=importlib.util.module_from_spec(sp);sys.modules['context']=context;os.environ['PHASE_FILTER_METHOD']='PSF';sp.loader.exec_module(context)
 denied=[]
 for label,call in [('owner',lambda:context.admission({})),('peer',context.native_authority)]:
  try:call()
  except RuntimeError as e:assert 'V2266'in str(e);denied.append(label)
  else:raise AssertionError('DORMANT_ADMISSION_WAS_OPEN')
 from recipe_namespace import adapt
 recipes,relocation,code=adapt(parent)
 from exec_guard import ExecGuard
 guard=ExecGuard(R,recipes['input_SHA256'],recipes);positive=guard.check_code(code);assert positive['role']=='independent_generic_prefix_audit_module'
 assert [r['code_sha256']for r in recipes['recipes'][:9]]==[r['code_sha256']for r in parent['recipes'][:9]]
 assert not guard.active and context.ACTIVE_EXEC_GUARD is None
 assert not any(n in sys.modules for n in ['numpy','mujoco','torch','jax','scipy'])
 print(json.dumps(dict(source_join_checks_passed=True,compiled_modules=len(files),unchanged_original32_modules=len(unchanged),driver_AST_exact_after_namespace_erasure=True,entry_AST_exact_after_lease_erasure=True,context_AST_exact_after_pin_hook_erasure=True,history_AST_exact_after_checked_constructor_erasure=True,actual_context_Deny_calls=denied,qualified_gate_slots=7,source_guard_lifetime_join_implemented=True,namespace_compiler_positive=positive,namespace_relocation=relocation,recipe_manifest=recipes,guard_installed=False,scientific_full_runtime_qualified=False,original_model_factory_runner_predictor_history_auditor_calls=0,Source_numeric_native_IO_replay_audit=0,formal48_executed=0,wall_s=time.monotonic()-start),separators=(',',':')))
if __name__=='__main__':main()
