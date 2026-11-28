"""New namespace source joins; no closed compiler/scan matrix rerun."""
import ast,copy,hashlib,importlib.util,json,os,sys,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;OLD=R/'experiments/v2266_driver_exec_guard_join'
def dump(s):return ast.dump(ast.parse(s),include_attributes=False)
def main():
 assert os.sched_getaffinity(0)=={0};start=time.monotonic();parent=json.loads(sys.argv[1]);sys.path[:0]=[str(C),str(R)]
 files=sorted(C.glob('*.py'))
 for p in files:compile(p.read_bytes(),str(p),'exec')
 def norm(s):return s.replace('v2271_joined_initializer_recording_driver','v2266_driver_exec_guard_join').replace('V2271_','V2266_')
 old_driver=(OLD/'driver.py').read_text();new_driver=norm((C/'driver.py').read_text()).replace("C/'physical_binding.py'","R/'experiments/v1449_route_initializer_binding/lifecycle.py'")
 assert dump(new_driver)==dump(old_driver);assert isinstance(ast.parse(new_driver).body[1],ast.Raise)
 assert dump(norm((C/'entry.py').read_text()))==dump((OLD/'entry.py').read_text())
 assert dump(norm((C/'context.py').read_text()))==dump((OLD/'context.py').read_text())
 session=norm((C/'source_session.py').read_text()).replace("len(recipes['recipes'])==11","len(recipes['recipes'])==10")
 assert dump(session)==dump((OLD/'source_session.py').read_text())
 assert (C/'factory.py').read_bytes()==(R/'experiments/v2270_initializer_planner_code_binding/factory.py').read_bytes()
 assert (C/'exec_guard.py').read_bytes()==(R/'experiments/v2270_initializer_planner_code_binding/exec_guard.py').read_bytes()
 assert (C/'frontier.py').read_bytes()==(R/'experiments/v2269_scan_frontier_join/frontier.py').read_bytes()
 gate=ast.parse((C/'driver_binding.py').read_text());cl=next(n for n in gate.body if isinstance(n,ast.ClassDef)and n.name=='RecordingGate');cl.body=[n for n in cl.body if not isinstance(n,ast.FunctionDef)or n.name!='can_error_stop']
 gate_text=ast.unparse(gate).replace('from frontier import ScanFrontier','from experiments.v2269_scan_frontier_join.frontier import ScanFrontier')
 assert dump(gate_text)==dump((R/'experiments/v2269_scan_frontier_join/driver_binding.py').read_text())
 old_scene=(R/'experiments/v1067_causal_replan_brake_reserve/scene_binding.py').read_text();scene=(C/'scene_binding.py').read_text()
 scene=scene.replace("O=R/'runs/v2271_joined_initializer_recording_driver'","O=R/'runs/v1067_causal_replan_brake_reserve_preparation'")
 scene=scene.replace('\nimport functools,types\nfrom context import ACTIVE_EXEC_GUARD','')
 hook=" checked=load('V2271_checked_initializer_factory',C/'factory.py')\n assert ACTIVE_EXEC_GUARD is not None and ACTIVE_EXEC_GUARD.active,'INITIALIZER_FACTORY_REQUIRES_ACTIVE_SOURCE_GUARD'\n factory=types.ModuleType('factory');factory.__file__=str(C/'factory.py')\n factory.ContextReady=checked.ContextReady\n factory.initialize=functools.partial(checked.initialize,source_guard=ACTIVE_EXEC_GUARD)"
 assert scene.count(hook)==1;scene=scene.replace(hook," factory=load('v1062_gpu_disabled_factory',C/'factory.py')");assert dump(scene)==dump(old_scene)
 old_physical=ast.parse((R/'experiments/v1449_route_initializer_binding/lifecycle.py').read_text());old_fn=next(n for n in old_physical.body if isinstance(n,ast.FunctionDef)and n.name=='physical_binding')
 new_physical=ast.parse((C/'physical_binding.py').read_text().replace("C/'scene_binding.py'","R/'experiments/v1067_causal_replan_brake_reserve/scene_binding.py'"));new_fn=next(n for n in new_physical.body if isinstance(n,ast.FunctionDef)and n.name=='physical_binding');assert ast.dump(new_fn)==ast.dump(old_fn)
 unchanged=[];changed={'driver.py','context.py','entry.py','history_binding.py','driver_binding.py','exec_guard.py','source_session.py'}
 for p in files:
  if (OLD/p.name).exists()and p.name not in changed and p.name not in {'recipe_namespace.py','inspect_join.py','deliver.py'}:
   assert p.read_bytes()==(OLD/p.name).read_bytes(),p.name;unchanged.append(p.name)
 for n in ['arena.py','SCENE_CASES.json']:assert(C/n).read_bytes()==(R/'experiments/v1067_causal_replan_brake_reserve'/n).read_bytes()
 os.environ['PHASE_FILTER_METHOD']='PSF';sp=importlib.util.spec_from_file_location('context',C/'context.py');ctx=importlib.util.module_from_spec(sp);sys.modules['context']=ctx;sp.loader.exec_module(ctx)
 denied=[]
 for label,call in [('owner',lambda:ctx.admission({})),('peer',ctx.native_authority)]:
  try:call()
  except RuntimeError as e:assert 'V2271'in str(e);denied.append(label)
  else:raise AssertionError('DORMANT_ADMISSION_OPEN')
 from recipe_namespace import adapt
 recipes,relocation,compiled=adapt(parent)
 from exec_guard import ExecGuard
 guard=ExecGuard(R,recipes['input_SHA256'],recipes);positive=guard.check_code(compiled);assert positive['role']=='independent_generic_prefix_audit_module'
 old_codes={r['role']:r['code_sha256']for r in parent['recipes']};new_codes={r['role']:r['code_sha256']for r in recipes['recipes']}
 assert len(old_codes)==len(new_codes)==11
 changes=[k for k in old_codes if old_codes[k]!=new_codes[k]];assert changes==['independent_generic_prefix_audit_module']
 assert ctx.ACTIVE_EXEC_GUARD is None and not guard.active
 assert not any(n in sys.modules for n in ['numpy','torch','mujoco','jax','scipy'])
 witnesses=[]
 for p in [OLD/'driver.py',OLD/'driver_binding.py',R/'experiments/v2269_scan_frontier_join/driver_binding.py',R/'experiments/v2270_initializer_planner_code_binding/factory.py',R/'experiments/v2270_initializer_planner_code_binding/exec_guard.py',R/'experiments/v1067_causal_replan_brake_reserve/scene_binding.py',R/'experiments/v1449_route_initializer_binding/lifecycle.py']:
  raw=p.read_bytes();witnesses.append(dict(path=str(p.relative_to(R)),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
 print(json.dumps(dict(actual_driver_source_joins_checked=True,compiled_modules=len(files),unchanged_parent_modules=len(unchanged),driver_scene_physical_session_gate_AST_erasures_exact=True,shared_arena_cases_byte_exact=True,actual_new_context_Deny_calls=denied,checked_factory_and_scan_frontier_selected_in_new_source=True,scan_poison_also_refuses_errorstop_entry=True,namespace_compiler_positive=positive,namespace_relocation=relocation,recipe_manifest=recipes,inherited_compiler_bodies_not_retested=10,only_generic_namespace_code_digest_changed=True,guard_installed=False,actual_new_factory_or_physical_binding_or_scan_or_original_methods_called=0,source_model_numeric_native_IO_replay_audit=0,scientific_full_runtime_qualified=False,formal48_executed=0,source_witnesses=witnesses,wall_s=time.monotonic()-start),separators=(',',':')))
if __name__=='__main__':main()
