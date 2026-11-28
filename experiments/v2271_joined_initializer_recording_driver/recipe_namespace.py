"""Relocate only source provenance and one compiler filename for new driver.

The eleven closed compiler recipe bodies are not retested. The generic-audit AST
needs one new compilation because its actual filename is namespace dependent.
"""
import ast,copy,hashlib,json,sys
from pathlib import Path
from code_identity import code_sha
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def adapt(parent):
    assert parent['compiler_and_namespace_checks_passed']and parent['guard_installed']is False and len(parent['recipes'])==11
    rows=copy.deepcopy(parent['recipes']);old=R/'experiments/v2266_driver_exec_guard_join'
    assert (C/'response.py').read_bytes()==(old/'response.py').read_bytes()
    for row in rows:
        if row['role'].startswith('factory_runner_seed_'):
            row['transform_source']=str((C/'factory.py').relative_to(R));row['transform_source_sha256']=sha(C/'factory.py')
        if row['role']=='initializer_planner_FunctionType_code':
            row['factory_transform_source']=str((C/'factory.py').relative_to(R));row['factory_transform_source_sha256']=sha(C/'factory.py')
        if row['role']=='history_guard_FunctionType_code':
            row['transform_source']=str((C/'history_binding.py').relative_to(R));row['transform_source_sha256']=sha(C/'history_binding.py')
        if row['role']=='prediction_recipe_reconstruct_module':
            row['origin']=str((C/'response.py').relative_to(R));row['origin_sha256']=sha(C/'response.py')
    original_path=R/'experiments/v1195_eight_gib_timed_refuge/audit_refusal.py';original=next(n for n in ast.parse(original_path.read_bytes()).body if isinstance(n,ast.FunctionDef)and n.name=='audit')
    cursor=next(i for i,n in enumerate(original.body)if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='segments'for t in n.targets));assert cursor>10
    prefix=copy.deepcopy(original.body[:cursor]);seam=ast.parse((C/'generic_audit.py').read_bytes());call=next(n for n in ast.walk(seam)if isinstance(n,ast.Call)and ast.unparse(n.func)=='ast.parse'and isinstance(n.args[0],ast.Constant)and n.args[0].value.startswith('return dict'))
    original.body=prefix+ast.parse(call.args[0].value).body;original=ast.fix_missing_locations(original)
    compiled=compile(ast.Module(body=[original],type_ignores=[]),str(C/'audit_component.py'),'exec',dont_inherit=True,optimize=sys.flags.optimize)
    selected=next(row for row in rows if row['role']=='independent_generic_prefix_audit_module')
    old_digest=selected['code_sha256'];selected.update(transform_source=str((C/'generic_audit.py').relative_to(R)),transform_source_sha256=sha(C/'generic_audit.py'),code_sha256=code_sha(compiled),filename=str(C/'audit_component.py'))
    assert old_digest!=selected['code_sha256']
    inputs=dict(parent['input_SHA256'])
    for row in rows:
        for key in ['origin','transform_source']:
            if key in row:
                p=R/row[key];expected=row['origin_sha256'if key=='origin'else'transform_source_sha256'];assert sha(p)==expected;inputs[row[key]]=expected
    report=dict(parent,input_SHA256=inputs,new_compiled_production_recipes=1,inherited_V2270_compiler_record=True,schema=2,namespace=str(C.relative_to(R)),recipes=rows,guard_installed=False,full_runtime_closure_qualified=False,namespace_audit_recompiled_only=1,inherited_compiler_bodies_not_retested=10,actual_original_functions_executed=0)
    return report,dict(role=selected['role'],old_code_sha256=old_digest,new_code_sha256=selected['code_sha256'],changed_only_compiler_filename=True,original_audit_prefix_statements=cursor),compiled
