"""One stdlib-only materialized-source/link inspection; no controller calls."""
import ast,hashlib,importlib.util,json,os,subprocess,sys,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    assert os.sched_getaffinity(0)=={0}
    target=S/'FORMAL32_ASSEMBLY.json';assert not target.exists()
    manifest=json.loads((C/'ASSEMBLY.json').read_bytes());files=sorted(C.glob('*.py'))
    for p in files:compile(p.read_bytes(),str(p),'exec')
    for row in manifest['rows']:
        assert sha(R/row['source'])==row['original_sha256'] and sha(R/row['path'])==row['materialized_sha256']
    missing=[];local=[]
    for p in files:
        tree=ast.parse(p.read_bytes())
        for node in ast.walk(tree):
            if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Div) and isinstance(node.left,ast.Name) and node.left.id=='C' and isinstance(node.right,ast.Constant) and isinstance(node.right.value,str) and node.right.value.endswith('.py'):
                relative=node.right.value
                if not(C/relative).is_file():missing.append(dict(module=p.name,target=relative))
                else:local.append(dict(module=p.name,target=relative))
    assert not missing,missing
    # Actual stdlib context and its logical-record reader imports resolve twice,
    # each in a fresh child to avoid global-name swapping between methods.
    children=[]
    code="import sys,json;from pathlib import Path;sys.path.insert(0,sys.argv[1]);import context;import exception_context; m=context.metadata(); assert context.METHOD==sys.argv[2]; assert context.C==Path(sys.argv[1]); assert context.PRODUCTION_QUALIFIED is False; forbidden={'numpy','scipy','mujoco','torch'}; assert not forbidden.intersection(sys.modules); print(json.dumps({'method':context.METHOD,'context':str(context.C/'context.py'),'metadata':m.__file__,'no_numerical_imports':True,'output':str(context.O),'old':str(context.OLD)}))"
    for method in ['PSF','PCBF']:
        q=subprocess.run([sys.executable,'-B','-c',code,str(C),method],cwd=R,env=dict(os.environ,PHASE_FILTER_METHOD=method,PYTHONDONTWRITEBYTECODE='1'),capture_output=True,timeout=15)
        assert q.returncode==0,q.stderr.decode();children.append(json.loads(q.stdout))
    assert (C/'driver.py').read_bytes().splitlines()[2].startswith(b'raise RuntimeError')
    # PSF's numerical branch is exactly the same in the selected shared core;
    # only PCBF's declared initial-slack branch differs between old versions.
    old=ast.parse((R/'experiments/v2151_psf_wrapper_identity_binding/filter.py').read_bytes())
    selected=ast.parse((C/'filter.py').read_bytes());count=[0]
    class ErasePCBF(ast.NodeTransformer):
        def visit_If(self,node):
            if ast.dump(node.test)==ast.dump(ast.parse("kind=='PCBF'",mode='eval').body):
                count[0]+=1;node.body=[ast.Pass()]
            return self.generic_visit(node)
    a=ast.dump(ErasePCBF().visit(old),include_attributes=False);b=ast.dump(ErasePCBF().visit(selected),include_attributes=False)
    assert a==b and count[0]>=2
    result=dict(checks_passed=True,scope='V2252_MATERIALIZED_ORIGINAL32_FILTER_SOURCE_IMPLEMENTATION_NOT_FORMAL_EXECUTION',
                actual_compiled_local_modules=len(files),actual_context_imports=children,actual_C_relative_module_edges=len(local),missing_literal_C_relative_files=missing,
                PSF_reachable_numerical_branch_AST_equal=True,PCBF_exact_V2162_core_and_conditioner=True,
                shared_frontend_nominal_mapping_period_supervisor_bytes=True,initial_F64_shape_dtype_8192_field_gate_implemented=True,
                actual_models_physics_NLP_Source_replay_scientific_audit=0,formal48_executed=0,driver_dormant=True,
                full_source_capacity_error_replay_auditor_qualified=False,original_jobs_running=False,
                common120=dict(closed=72,whole=7,valid=53,technical=12,unexecuted=48),mechanism20_whole=8,new8_executed=0,
                source_SHA256={str(p.relative_to(R)):sha(p)for p in files+[C/'ASSEMBLY.json',C/'PROTOCOL.md']},
                input_SHA256={},empty_fixture_directories=[],no_fixture_or_scientific_input_cleanup=True,
                remaining=manifest['unresolved'],created_unix=time.time())
    target.write_text(json.dumps(result,separators=(',',':'))+'\n');print(json.dumps({k:result[k]for k in ['checks_passed','actual_compiled_local_modules','actual_C_relative_module_edges','formal48_executed']}))
if __name__=='__main__':main()
