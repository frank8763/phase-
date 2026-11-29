"""Compile only the actual corrected factory's six fixed runner string edits."""
import ast,copy,hashlib,importlib.util,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
OLD=R/'experiments/v2271_joined_initializer_recording_driver'
NEW=R/'experiments/v2280_full_initializer_guard_lifetime'
REPORT_SHA='d4f5844716532364c1100699f9fc74a983523054c4a32cbcbba7e91637aa7a5a'
sha=lambda raw:hashlib.sha256(raw).hexdigest()
spec=importlib.util.spec_from_file_location('V2282_structural_code_identity',OLD/'code_identity.py')
identity=importlib.util.module_from_spec(spec);spec.loader.exec_module(identity)

def slice_(path):
    f=next(n for n in ast.parse(path.read_bytes()).body if isinstance(n,ast.FunctionDef)and n.name=='initialize')
    body=f.body
    if path.parent==NEW:body=next(n for n in body if isinstance(n,ast.Try)).body
    names={'gpu_anchor','old','noise_anchor','anchor','reset_anchor','constructor_anchor'}
    selected=[]
    for n in body:
        if isinstance(n,ast.FunctionDef):break
        if isinstance(n,ast.Assign)and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            name=n.targets[0].id
            if name in names or(name=='source'and isinstance(n.value,ast.Call)and isinstance(n.value.func,ast.Attribute)and n.value.func.attr=='replace'):
                selected.append(copy.deepcopy(n))
        elif isinstance(n,ast.Assert)and 'source.count' in ast.unparse(n.test):selected.append(copy.deepcopy(n))
    assert len(selected)==18
    return ast.fix_missing_locations(ast.Module(body=selected,type_ignores=[]))

def derive():
    actual=slice_(NEW/'factory.py');previous=slice_(OLD/'factory.py')
    assert ast.dump(actual,include_attributes=False)==ast.dump(previous,include_attributes=False),'ACTUAL_FACTORY_REWRITE_CHANGED'
    registry=R/'runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json'
    seeds=sorted({row['task']['seed']for row in json.loads(registry.read_bytes())['tasks']})
    assert seeds==[10060001,10060009,10060017]
    # Expected code digests were ACTUALLY restored from the immutable old report,
    # not inferred from compiling the new source itself.
    expected={10060001:('799ad0f4bc7b6593eaea33996acd2aa16ea9e52a455b95afbd1b50eaed4412e6','58b7482183c159de0efb3c281d78705b997269a8b503d95719d70499128a116f'),10060009:('8963968ebdfff3369e0eafddc7fb1b8667f40d936151a8dc668437ce267414b0','b4859526861cf8f98f2466655aeb00f11aede486e4ad9d732faf5aafdfd879f4'),10060017:('a2b043793b43f8625562d7130139b1252ffc207cbafbf0160fb74e05c7471cd9','e96e5d07711e16b94435bad9c37bd06aa765e9077bede92283e0b61f33f25f98')}
    assert sys.implementation.cache_tag=='cpython-310' and sys.flags.optimize==0
    runner=R/'current/runner.py';raw=runner.read_bytes();rows=[]
    rewrite=compile(actual,str(NEW/'factory.py'),'exec',dont_inherit=True)
    for seed in seeds:
        scope=dict(source=raw.decode(),task_seed=seed)
        exec(rewrite,scope)
        derived=scope['source'].encode();code=compile(derived,str(runner),'exec',dont_inherit=True,optimize=0)
        assert(sha(derived),identity.code_sha(code))==expected[seed]
        rows.append(dict(role='factory_runner_seed_'+str(seed),derived_source_sha256=sha(derived),code_sha256=identity.code_sha(code),filename=str(runner),body_executed=False))
    return rows,sha(ast.dump(actual,include_attributes=False).encode())

def build(original_report_raw):
    assert type(original_report_raw)is bytes and sha(original_report_raw)==REPORT_SHA
    parent=json.loads(original_report_raw)['recipe_manifest']
    assert parent['namespace']==str(OLD.relative_to(R)) and len(parent['recipes'])==11 and parent['guard_installed']is False
    assert parent['implementation_cache_tag']==sys.implementation.cache_tag and parent['compile_optimize']==sys.flags.optimize
    derived,slice_sha=derive();observed={row['role']:row for row in derived}
    result=copy.deepcopy(parent)
    for row in result['recipes']:
        if row['role'].startswith('factory_runner_seed_'):
            assert row['code_sha256']==observed[row['role']]['code_sha256'] and row['derived_source_sha256']==observed[row['role']]['derived_source_sha256']
            row['transform_source']=str((NEW/'factory.py').relative_to(R));row['transform_source_sha256']=sha((NEW/'factory.py').read_bytes())
        if row['role']=='initializer_planner_FunctionType_code':
            row['factory_transform_source']=str((NEW/'factory.py').relative_to(R));row['factory_transform_source_sha256']=sha((NEW/'factory.py').read_bytes())
        if row['role']=='initializer_pin_function_module':
            row['transform_source']=str((C/'assembly.py').relative_to(R));row['transform_source_sha256']=sha((C/'assembly.py').read_bytes())
    result.update(namespace=str(C.relative_to(R)),actual_factory_literal_slice_AST_SHA256=slice_sha,all11_runtime_code_digests_unchanged=True,guard_installed=False,full_runtime_closure_qualified=False)
    for p in list(C.glob('*.py'))+[NEW/n for n in ['factory.py','scene_binding.py','arena.py','SCENE_CASES.json','KNOWN_FIELD.json']]:result['input_SHA256'][str(p.relative_to(R))]=sha(p.read_bytes())
    return result
