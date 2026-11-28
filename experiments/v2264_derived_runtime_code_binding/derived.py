"""Exact recipes for the three observed runtime derived exec fragments.

Only parse/compile source and transform AST. No original owner/library function,
array package, DLL or physical code is executed by build().
"""
import ast,hashlib,importlib.util,marshal,sys
from pathlib import Path
C=Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('V2264_exact_cache_AST',C/'cache_transform.py');transform=importlib.util.module_from_spec(sp);sp.loader.exec_module(transform)
sha=lambda raw:hashlib.sha256(raw).hexdigest()
from code_identity import code_sha
def path(root,name):
    root=Path(root).absolute();p=root/name;assert p.is_relative_to(root)
    for q in [p,*p.parents]:
        if q==root.parent:break
        assert not q.is_symlink(),'DERIVED_SOURCE_SYMLINK'
    assert p.is_file();return p
def compile_module(raw,filename):return compile(raw,str(filename),'exec',dont_inherit=True,optimize=sys.flags.optimize)
def tail(fn):
    return [ast.dump(n,include_attributes=False)for n in fn.body if isinstance(n,ast.Return)or(isinstance(n,ast.Assign)and not any(isinstance(t,ast.Name)and t.id in {'source','digest','cache','target'}for t in n.targets))]
def build(root):
    root=Path(root).absolute();cached=path(root,'experiments/v1635_original_cached_backends/cached_libraries.py');cached_raw=cached.read_bytes();cached_tree=ast.parse(cached_raw)
    original_class=next(n for n in ast.walk(cached_tree)if isinstance(n,ast.ClassDef)and n.name=='CacheOnly')
    actual_class=next(n for n in ast.parse((C/'cache_transform.py').read_bytes()).body if isinstance(n,ast.ClassDef))
    assert ast.dump(original_class)==ast.dump(actual_class),'CACHE_TRANSFORMER_AST_NOT_ORIGINAL'
    owner=path(root,'experiments/v1067_causal_replan_brake_reserve/owner.py');original=owner.read_bytes();assert original.count(b'from execute import execute')==1
    rebound=original.replace(b'from execute import execute',b'execute = None');code=compile_module(rebound,owner)
    rows=[dict(role='owner_execute_disabled',origin=str(owner.relative_to(root)),origin_sha256=sha(original),derived_source_sha256=sha(rebound),code_sha256=code_sha(code),filename=str(owner),rewrite_count=1,body_executed=False)]
    codes=[code]
    for name,fast in [('experiments/v1067_causal_replan_brake_reserve/planner.py',False),('experiments/v1046_retreat_entry_timed_route/fast_predict.py',True)]:
        p=path(root,name);raw=p.read_bytes();tree=ast.parse(raw);fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='library');before=tail(fn)
        change=transform.CacheOnly();fn=change.visit(fn);assert change.rebound==change.refused==1 and change.removed==(1 if fast else 0)
        assert tail(fn)==before,'ORIGINAL_DLL_SIGNATURE_OR_RETURN_CHANGED'
        module=ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[]));code=compile_module(module,cached)
        rows.append(dict(role='fast_cache_only'if fast else'planner_cache_only',origin=name,origin_sha256=sha(raw),transform_source=str(cached.relative_to(root)),transform_source_sha256=sha(cached_raw),derived_AST_sha256=sha(ast.dump(module,include_attributes=False).encode()),code_sha256=code_sha(code),filename=str(cached),cache_rebound=change.rebound,compiler_condition_replaced_by_refusal=change.refused,mkdir_removed=change.removed,signature_return_AST_exact=True,body_executed=False));codes.append(code)
    return dict(schema=1,python_version=sys.version,implementation_cache_tag=sys.implementation.cache_tag,compile_optimize=sys.flags.optimize,path_sensitive_code_digest=True,recipes=rows,full_runtime_closure_qualified=False,source_model_DLL_numeric_native_execution=0),codes
