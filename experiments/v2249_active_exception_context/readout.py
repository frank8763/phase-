"""Whole dormant-driver AST erasure and original-interpreter language probe."""
import ast,hashlib,importlib.util,json,os,signal,subprocess,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    assert os.sched_getaffinity(0)=={0};signal.alarm(120)
    out=S/'ACTIVE_EXCEPTION_CONTEXT.json';assert not out.exists()
    original=R/'experiments/v2235_guarded_driver_integration/driver.py';old=ast.parse(original.read_bytes());new=ast.parse((C/'driver.py').read_bytes())
    assert isinstance(new.body[1],ast.Raise),'DORMANT_DENIAL_NOT_BEFORE_IMPORTS'
    removed=[]
    class Erase(ast.NodeTransformer):
        def visit_ImportFrom(self,node):
            if node.module=='exception_context':removed.append('import');return None
            return node
        def visit_Expr(self,node):
            if isinstance(node.value,ast.Call)and isinstance(node.value.func,ast.Name)and node.value.func.id=='require_clear_exception_context':
                assert not node.value.args and not node.value.keywords;removed.append('guard');return None
            return self.generic_visit(node)
    assert ast.dump(Erase().visit(new),include_attributes=False)==ast.dump(old,include_attributes=False)
    assert sorted(removed)==['guard','guard','import']
    sp=importlib.util.spec_from_file_location('V2249_readonly_Phase',R/'experiments/v2241_parent_readonly_transport/namespace.py');ns=importlib.util.module_from_spec(sp);sp.loader.exec_module(ns)
    q=subprocess.run(['taskset','-c','0','nice','-n','19',*ns.command(C/'probe.py')],cwd=R,capture_output=True,timeout=100)
    assert q.returncode==0 and len(q.stdout)<=4096 and len(q.stderr)<=4096,'LANGUAGE_PROBE_FAILED'
    probe=json.loads(q.stdout);assert probe['passed']and probe['python'].startswith('3.10.')
    paths=[original,R/'experiments/v2151_psf_wrapper_identity_binding/native_client.py',R/'experiments/v2151_psf_wrapper_identity_binding/native_worker.py',R/'experiments/v2231_all_exception_capture/observer.py',R/'experiments/v2241_parent_readonly_transport/namespace.py']
    result=dict(first_probe_parse_failure_retained=True,prefreeze_whitespace_repairs=1,namespace_probe_launches=2,first_namespace_callbacks=0,checks_passed=True,scope='SOURCE_BOUND_DORMANT_DRIVER_GATE_AND_REAL_PYTHON_EXCEPTION_SEMANTICS_NOT_PHYSICAL',whole_driver_AST_exact_after_import_two_guard_erasure=True,dormant_denial_preserved=True,probe=probe,stdout_sha256=hashlib.sha256(q.stdout).hexdigest(),stderr_sha256=hashlib.sha256(q.stderr).hexdigest(),external_active_context_refused_before_callback=True,caught_error_original200closure_not_shortened=True,all_internal_exception_source_strings_bounded=False,catalog_model_fullnormal_context_source_replay_auditor_qualified=False,original_Source_model_NLP_native_replay_scientific_audit_calls=0,formal_remaining=48,new_global_credit=0,source_SHA256={str(p.relative_to(R)):sha(p)for p in C.iterdir()if p.suffix in('.py','.md')},input_SHA256={str(p.relative_to(R)):sha(p)for p in paths},created_unix=time.time())
    raw=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(raw)<=4096
    with out.open('xb')as f:f.write(raw)
    print(json.dumps(dict(passed=True,driver_AST_exact=True,software_callbacks=probe['software_callbacks'],negative_contexts=probe['active_context_negatives'],physical_qualified=False)))
if __name__=='__main__':main()
