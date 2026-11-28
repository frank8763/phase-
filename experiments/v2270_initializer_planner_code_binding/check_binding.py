"""One new compiler/checker pass, no original main/plan or numeric imports."""
import ast,copy,hashlib,importlib.util,json,os,sys,time,types
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
sys.path.append(str(R/'experiments/v2266_driver_exec_guard_join'))
from compile_plan import build,ident
from exec_guard import ExecGuard

def main():
 assert os.sched_getaffinity(0)=={0};started=time.monotonic();parent=json.loads(sys.argv[1])
 report,codes,plan,original_code=build(parent);guard=ExecGuard(R,report['input_SHA256'],report)
 positive=[];negative=[]
 for code in codes:
  r=guard.check_code(code);assert r['role'].startswith('factory_runner_seed_');positive.append(r['role'])
 assert guard.check_code(plan)['role']=='initializer_planner_FunctionType_code';positive.append('exact_initializer_plan_code')
 # Compiler-only namespaces: object tokens, no imported numpy/mujoco/planner.
 name='V2270_EXPLICIT_UNIT_ONLY_MODULE';assert name not in sys.modules
 module=types.ModuleType(name);module.__file__=str(R/'current/footprint_map_b69_v513.py');module.np=object();module.base=object()
 original=types.FunctionType(original_code,vars(module),'plan');module.plan=original;sys.modules[name]=module
 def refusal(label,call):
  try:call()
  except (AssertionError,ValueError,TypeError):negative.append(label)
  else:raise AssertionError('NEGATIVE_ACCEPTED:'+label)
 try:
  ns=dict(vars(module));guard.validate_initializer_plan(plan,ns,'plan',None,None);positive.append('exact_namespace_copy_identity')
  changed=dict(ns,np=object());refusal('changed_global_object',lambda:guard.validate_initializer_plan(plan,changed,'plan',None,None))
  changed=dict(ns,unregistered=True);refusal('extra_global',lambda:guard.validate_initializer_plan(plan,changed,'plan',None,None))
  refusal('wrong_name',lambda:guard.validate_initializer_plan(plan,ns,'foreign',None,None))
  refusal('wrong_defaults',lambda:guard.validate_initializer_plan(plan,ns,'plan',(1,),None))
  refusal('wrong_closure',lambda:guard.validate_initializer_plan(plan,ns,'plan',None,(object(),)))
  refusal('changed_plan_code',lambda:guard.validate_initializer_plan(plan.replace(co_firstlineno=2),ns,'plan',None,None))
  refusal('raw_original_plan_code',lambda:guard.validate_initializer_plan(original_code,ns,'plan',None,None))
  sys.modules.pop(name);refusal('unregistered_actual_module',lambda:guard.validate_initializer_plan(plan,ns,'plan',None,None));sys.modules[name]=module
  refusal('inactive_lease_cannot_construct',lambda:guard.checked_initializer_plan(plan,ns,'plan',None,None))
  # The real entry would require CPU2 and independently qualified Source.
  refusal('CPU0_cannot_install_guard',lambda:guard.install(admission=lambda *_:'NEW_SCIENTIFIC_SOURCE_AND_RUNTIME_EXEC_ADMITTED'))
  assert not guard.active
 finally:sys.modules.pop(name,None)
 # Verify the new guard source changed only recipe cardinality + new methods.
 old=(R/'experiments/v2266_driver_exec_guard_join/exec_guard.py').read_text();new=(C/'exec_guard.py').read_text();tree=ast.parse(new);cl=next(n for n in tree.body if isinstance(n,ast.ClassDef)and n.name=='ExecGuard');cl.body=[n for n in cl.body if not isinstance(n,ast.FunctionDef)or n.name not in {'validate_initializer_plan','checked_initializer_plan'}]
 erased=ast.unparse(tree).replace('len(self.derived) == 11','len(self.derived) == 10');assert ast.dump(ast.parse(erased),include_attributes=False)==ast.dump(ast.parse(old),include_attributes=False)
 report.update(compiler_and_namespace_checks_passed=True,positive=positive,negative=negative,new_guard_AST_after_new_methods_count_erasure_exact=True,original_plan_function_object_constructed_as_UNIT_ONLY_not_called=True,actual_original_runner_main_or_plan_calls=0,actual_original_module_numeric_model_FFI_native_imports=0,guard_installed=False,fresh_factory_alias_and_driver_namespace_selected=False,original_120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,formal48_executed=0,wall_s=time.monotonic()-started)
 print(json.dumps(report,separators=(',',':')))
if __name__=='__main__':main()
