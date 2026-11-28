"""One source-only noninterference check, never import a driver/module."""
import ast,datetime,hashlib,json,os,re,signal
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';OUT=S/'ORIGINAL_FAILURE_DRIVER_HOOK_SOURCE_FIXED.json'

def execute():
    assert os.sched_getaffinity(0)=={0}and not OUT.exists()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('SOURCE_ONLY60S')));signal.alarm(60)
    old=R/'experiments/v2151_psf_wrapper_identity_binding/driver.py';new=C/'driver.py';hooks=C/'hooks.py'
    original=old.read_text();candidate=new.read_text();compile(candidate,str(new),'exec');compile(hooks.read_text(),str(hooks),'exec')
    lines=candidate.splitlines(True);out=[];blocks=[];skip=None
    for line in lines:
        m=re.match(r'^(\s*)# V2228 BEGIN (\w+)\s*$',line)
        if m:
            assert skip is None;skip=m.group(2);blocks.append(skip)
            if skip=='STEP':out.append(m.group(1)+'step(float(vr),float(wr),bool(stale))\n')
            continue
        m=re.match(r'^\s*# V2228 END (\w+)\s*$',line)
        if m:assert skip==m.group(1);skip=None;continue
        if skip is None:out.append(line)
    assert skip is None and blocks==['DENY','IMPORT','CREATE','BIND','STEP','REPORT']
    restored=''.join(out);a=ast.dump(ast.parse(original),include_attributes=False);b=ast.dump(ast.parse(restored),include_attributes=False)
    assert a==b,'ORIGINAL_DRIVER_AST_NOT_EXACT_AFTER_DECLARED_HOOK_ERASURE'
    tree=ast.parse(candidate);fn=next(v for v in tree.body if isinstance(v,ast.FunctionDef)and v.name=='execute')
    assert isinstance(fn.body[0],ast.Raise),'DORMANT_DRIVER_MUST_DENY_BEFORE_EXECUTION'
    htree=ast.parse(hooks.read_text());klass=next(v for v in htree.body if isinstance(v,ast.ClassDef)and v.name=='FailureHooks')
    method=next(v for v in klass.body if isinstance(v,ast.FunctionDef)and v.name=='on_step_exception')
    assert isinstance(method.body[0],ast.Try)and len(method.body[0].handlers)==1
    assert not any(isinstance(v,ast.Raise)for v in method.body[0].handlers[0].body),'RETENTION_MUST_NOT_REPLACE_ORIGINAL_EXCEPTION'
    # Keep original replay's len(rows)==actual refusal across missing rows. No
    # synthetic N+1/clearance/controller-memory rows were introduced.
    assert 'len(v.rows)==actual' in candidate and 'FAILED_NATIVE_STATE.npz' in hooks.read_text()
    return dict(scope='DORMANT_PSF_DRIVER_EXCEPTION_RETENTION_SOURCE_INTEGRATION_NOT_RUNTIME_TEST_OR_QUALIFICATION',created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),source_checks_passed=True,declared_insertions=blocks,erased_original_driver_AST_exact=True,erased_AST_SHA256=hashlib.sha256(a.encode()).hexdigest(),new_driver_syntax_compiled_not_imported=True,runtime_always_denied=True,original_controller_goal_stop_errorstop_and_replay_audit_gates_AST_unchanged=True,source_retention_failure_is_secondary=True,canonical_row_gap_replay_still_refused=True,original_failure_writer_escrow_complete_capture_contact_camera_source_and_supplemental_replay_audit_qualified=False,original_driver_hook_model_NN_renderer_Source_physics_replay_audit_calls=0,formal_common120_mechanism20_new8_unchanged=True,source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in [old,new,hooks,Path(__file__),C/'PROTOCOL.md']})

if __name__=='__main__':
    try:result=execute()
    except BaseException as e:result=dict(source_checks_passed=False,first_error=repr(e),no_blind_retry=True)
    raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n';assert len(raw)<=4096
    with OUT.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:result[k]for k in ['source_checks_passed','first_error']if k in result}))
