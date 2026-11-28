"""Compile original definitions, check identities, never evaluate a solver/query."""
import ast,hashlib,json,os,signal,sys,time,types
from pathlib import Path
from math_scope import FilterMathPair,DIRECTORIES,ORDER,R
C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tree(raw):return ast.dump(ast.parse(raw),include_attributes=False)
def main():
    assert os.sched_getaffinity(0)=={0};signal.alarm(120)
    out=S/'METHOD_LOCAL_MATH_SCOPE.json';assert not out.exists()
    files={directory+'/'+key+'.py':sha(R/directory/(key+'.py'))for directory in DIRECTORIES.values()for key in (*ORDER,'nominal')}
    old={name:sys.modules.get(name)for name in ('geometry','kinematics','oracle','filter')}
    decoys={name:types.ModuleType('DECOY_'+name)for name in old};sys.modules.update(decoys)
    failures=[]
    try:
        pair=FilterMathPair(files);pair._bound()
        assert all(sys.modules[n]is d for n,d in decoys.items())
        psf=pair.modules['PSF'];pcbf=pair.modules['PCBF']
        assert psf.filter is not pcbf.filter and psf.geometry is not pcbf.geometry
        assert psf.filter.solve.__globals__ is psf.filter.__dict__
        assert pcbf.filter.solve.__globals__ is pcbf.filter.__dict__
        for method,m in pair.modules.items():
            assert m.filter.values_jac.__globals__['feature']is m.geometry.feature
            assert m.filter.values_jac.__globals__['rollout_jac']is m.kinematics.rollout_jac
            resolver=m.filter.__dict__['__builtins__']['__import__']
            assert resolver('oracle')is m.oracle and resolver('geometry')is m.geometry
        assert pair.nominal_command is pair.nominal.command
        # Exactly the already registered PCBF initializer difference. This is
        # an AST/source comparison, not an auxiliary optimization evaluation.
        a=(R/DIRECTORIES['PSF']/'filter.py').read_text();b=(R/DIRECTORIES['PCBF']/'filter.py').read_text()
        assert a.count('np.maximum(initial,0.)+.01')==1
        assert tree(a.replace('np.maximum(initial,0.)+.01','np.maximum(initial,0.)'))==tree(b)
        nominal=[(R/d/'nominal.py').read_bytes()for d in DIRECTORIES.values()];assert nominal[0]==nominal[1]
        def rejected(label,fn):
            try:fn()
            except AssertionError:failures.append(label)
            else:raise AssertionError('NEGATIVE_ACCEPTED:'+label)
        missing=dict(files);missing.pop(DIRECTORIES['PCBF']+'/filter.py')
        rejected('missing_registered_PCBF_core',lambda:FilterMathPair(missing))
        wrong=dict(files);wrong[DIRECTORIES['PCBF']+'/filter.py']=files[DIRECTORIES['PSF']+'/filter.py']
        rejected('PSF_core_hash_substituted_for_PCBF',lambda:FilterMathPair(wrong))
        wrong=dict(files);wrong[DIRECTORIES['PCBF']+'/nominal.py']='0'*64
        rejected('changed_shared_nominal_binding',lambda:FilterMathPair(wrong))
        rejected('unknown_method_before_any_solve',lambda:pair.solve('UNKNOWN',None,None,None,None,None))
        for method,m in pair.modules.items():
            rejected(method+'_unscoped_late_import',lambda:m.filter.__dict__['__builtins__']['__import__']('mujoco'))
            original=m.filter.solve;m.filter.solve=lambda *a:None
            rejected(method+'_core_object_replacement',pair._bound);m.filter.solve=original
            original=m.geometry.feature;m.geometry.feature=lambda *a:None
            rejected(method+'_geometry_object_replacement',pair._bound);m.geometry.feature=original
        pair._bound();assert all(sys.modules[n]is d for n,d in decoys.items())
        assert all(sha(R/n)==h for n,h in files.items())
        result=dict(checks_passed=True,scope='ACTUAL_METHOD_LOCAL_MATH_IMPLEMENTATION_NOT_RUNTIME_DEPENDENCY_OR_PHYSICAL_QUALIFICATION',
            method_core_paths={m:d+'/filter.py'for m,d in DIRECTORIES.items()},
            exact_original_definitions_and_constant_statements_compiled=True,
            registered_PCBF_minimal_slack_initializer_not_silently_replaced_by_PSF_plus0p01=True,
            common_nominal_byte_identical_and_single_module_instance=True,
            process_global_aliases_unchanged_and_decoys_unused=True,
            actual_function_globals_and_late_oracle_resolver_method_local=True,
            negative_count=len(failures),negative_labels=failures,
            original_nominal_geometry_kinematics_controller_or_solver_function_calls=0,
            original_NLP_Source_factory_model_renderer_policy_physics_replay_scientific_audit_calls=0,
            stdlib_math_constant_initialization_executed=True,
            complete_worker_context_capacity_source_numpy_scipy_closure_and_independent_audit_qualified=False,
            original_PCBF_status8_refusal_and_other_closed_results_not_requeried=True,
            physical_authorized=False,formal_remaining=48,new_global_credit=0,
            input_SHA256=files,source_SHA256={str(p.relative_to(R)):sha(p)for p in C.iterdir()if p.suffix in('.py','.md')},created_unix=time.time())
        raw=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(raw)<=12288
        with out.open('xb')as f:f.write(raw)
        print(json.dumps(dict(checks_passed=True,method_local_cores=2,shared_nominal_instances=1,negative_count=len(failures),solver_calls=0)))
    finally:
        for n,v in old.items():
            if v is None:sys.modules.pop(n,None)
            else:sys.modules[n]=v
if __name__=='__main__':main()
