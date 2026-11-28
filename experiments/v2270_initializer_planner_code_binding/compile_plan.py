"""Exact initializer pure-string slice; no main/plan/numeric import execution."""
import ast,copy,contextlib,hashlib,importlib.util,inspect,io,json,sys,types
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('V2270_CODE_ID',R/'experiments/v2264_derived_runtime_code_binding/code_identity.py');ident=importlib.util.module_from_spec(sp);sp.loader.exec_module(ident)
sp=importlib.util.spec_from_file_location('V2270_PRIOR_LITERAL_EDITS',R/'experiments/v2265_production_derived_code_plan/production_recipes.py');literal=importlib.util.module_from_spec(sp);sp.loader.exec_module(literal)
sha=lambda raw:hashlib.sha256(raw).hexdigest()
def build(parent):
 assert len(parent['recipes'])==10 and not parent['guard_installed']
 runner=R/'current/runner.py';origin=R/'current/footprint_map_b69_v513.py';via=R/'current/footprint_map_b70_v513.py';factory=R/'experiments/v1067_causal_replan_brake_reserve/factory.py'
 rr=runner.read_bytes();raw=origin.read_bytes();tree=ast.parse(raw);plan=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='plan')
 # Match inspect.getsource's block extraction, without importing old module.
 original_text=''.join(inspect.getblock(raw.decode().splitlines(keepends=True)[plan.lineno-1:]))
 main=next(n for n in ast.parse(rr).body if isinstance(n,ast.FunctionDef)and n.name=='main')
 start=next(i for i,n in enumerate(main.body)if isinstance(n,ast.Import)and any(a.name=='re'and a.asname=='_v26_re'for a in n.names))
 stop=next(i for i,n in enumerate(main.body)if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='_v23_compiled'for t in n.targets))
 assert start<stop and main.body[stop].lineno==260
 selected=copy.deepcopy(main.body[start:stop+1]);module=ast.fix_missing_locations(ast.Module(body=selected,type_ignores=[]))
 scope=dict(_v23_plan_source=original_text,_v23_original_plan=types.SimpleNamespace(__code__=types.SimpleNamespace(co_filename=str(origin))))
 stream=io.StringIO()
 with contextlib.redirect_stdout(stream):exec(compile(module,str(runner),'exec',dont_inherit=True),scope)
 compiled=scope['_v23_compiled'];code=next(c for c in compiled.co_consts if isinstance(c,types.CodeType)and c.co_name=='plan')
 full=compile(raw,str(origin),'exec',dont_inherit=True,optimize=sys.flags.optimize)
 original_code=next(c for c in full.co_consts if isinstance(c,types.CodeType)and c.co_name=='plan')
 inputs={str(p.relative_to(R)):sha(p.read_bytes())for p in [runner,origin,via,factory,C/'factory.py',C/'exec_guard.py',Path(__file__)]}
 # Exact source chain, not an inferred alternate planner alias.
 assert "old = importlib.util.module_from_spec(spec)"in via.read_text() and "'footprint_map_b69_v513.py'"in via.read_text()
 factory_new=(C/'factory.py').read_text();factory_old=factory.read_text();erased=factory_new.replace('def initialize(seed,out,*,source_guard):','def initialize(seed,out):')
 additions=["    constructor_anchor='_v23_types.FunctionType('\n    assert source.count(constructor_anchor)==1\n    source=source.replace(constructor_anchor,'_phase_checked_runner_plan(',1)\n",'    assert source_guard.active\n    module._phase_checked_runner_plan=source_guard.checked_initializer_plan\n']
 for addition in additions:assert erased.count(addition)==1;erased=erased.replace(addition,'')
 assert ast.dump(ast.parse(erased),include_attributes=False)==ast.dump(ast.parse(factory_old),include_attributes=False)
 rows=copy.deepcopy([r for r in parent['recipes']if not r['role'].startswith('factory_runner_seed_')]);assert len(rows)==7
 codes=[]
 registry=R/'runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json';regraw=registry.read_bytes();locked=json.loads(regraw);seeds=sorted({x['task']['seed']for x in locked['tasks']});assert seeds==[10060001,10060009,10060017]
 inputs[str(registry.relative_to(R))]=sha(regraw)
 for seed in seeds:
  rewritten,edits=literal.factory_source(factory.read_bytes(),rr,seed);text=rewritten.decode();anchor='_v23_types.FunctionType(';assert text.count(anchor)==1
  changed=text.replace(anchor,'_phase_checked_runner_plan(',1);assert changed.replace('_phase_checked_runner_plan(',anchor,1)==text
  derived=compile(changed,str(runner),'exec',dont_inherit=True,optimize=sys.flags.optimize);codes.append(derived)
  rows.append(dict(role='factory_runner_seed_'+str(seed),origin=str(runner.relative_to(R)),origin_sha256=sha(rr),transform_source=str((C/'factory.py').relative_to(R)),transform_source_sha256=sha(factory_new.encode()),filename=str(runner),code_sha256=ident.code_sha(derived),registry_sha256=sha(regraw),task_seed=seed,original_scenario_rewrite_count=5,checked_constructor_name_substitutions=1,original_rewrite_AST_sha256=edits,derived_source_sha256=sha(changed.encode()),body_executed=False))
 rows.append(dict(role='initializer_planner_FunctionType_code',origin=str(origin.relative_to(R)),origin_sha256=sha(raw),transform_source=str(runner.relative_to(R)),transform_source_sha256=sha(rr),factory_transform_source=str((C/'factory.py').relative_to(R)),factory_transform_source_sha256=sha(factory_new.encode()),filename=str(origin),code_sha256=ident.code_sha(code),original_function_code_sha256=ident.code_sha(original_code),source_rewrite_statement_AST_sha256=sha(ast.dump(module).encode()),source_text_sha256=sha(original_text.encode()),derived_source_sha256=sha(scope['_v23_plan_source'].encode()),body_executed=False))
 assert len(rows)==11 and len({x['code_sha256']for x in rows})==11
 source=dict(parent['input_SHA256']);source.update(inputs)
 for r in rows:
  for key in ['origin','transform_source']:
   if key in r:source[r[key]]=r[key+'_sha256']
 report=dict(schema=1,implementation_cache_tag=sys.implementation.cache_tag,compile_optimize=sys.flags.optimize,recipes=rows,input_SHA256=source,namespace=str(C.relative_to(R)),inherited_nonfactory_records_not_rebuilt=7,superseded_original_factory_records=copy.deepcopy([r for r in parent['recipes']if r['role'].startswith('factory_runner_seed_')]),new_active_compiler_recipes=4,total_active_recipes=11,actual_compile_calls=6,exact_original_string_rewrite_statements_executed=len(selected),exact_original_regex_lambda_executed=True,original_runner_main_or_plan_functions_called=False,rewrite_stdout=stream.getvalue(),factory_AST_exact_after_hook_erasure=True,guard_installed=False,full_runtime_closure_qualified=False)
 return report,codes,code,original_code
