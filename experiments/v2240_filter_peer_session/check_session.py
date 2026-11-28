"""Wire/control fixtures only; real math core and worker are never called."""
import ast,hashlib,json,os,signal,time
from pathlib import Path
from session import FilterSession,PROFILES,digest,R
C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def frame(method,k=0):
    known={'known_rectangles':[],'known_circles':[]}
    current=dict(method=method,run_id='explicit_fixture',native=k,sim_time=.01*k,pose=[0.,0.,0.],nominal_twist=[.08,0.],gear=1,causal=None,physical_authority=False,public_known=known,public_known_sha256=digest(known))
    current['input_sha256']=digest(current)
    request=dict(method=method,run_id=current['run_id'],origin_native=k,origin_sim_time=current['sim_time'],input_sha256=current['input_sha256'],case=dict(pose=current['pose'],nominal=current['nominal_twist'],gear=1,causal=None,sim_time=current['sim_time']),physical_authority=False,model_identity='EXPLICIT_IDEAL_KINEMATIC_ONLY',public_known=known)
    request['request_sha256']=digest(request)
    return dict(current=current,request=request)
def raw(f):return json.dumps(f,allow_nan=False).encode()+b'\n'
class FixtureCore:
    def __init__(self,mode='positive_slack'):self.mode=mode;self.calls=0
    def solve(self,method,np,minimize,case,known,observe):
        self.calls+=1
        if self.mode!='no_library':
            minimize();observe(dict(stage='AUXILIARY',status=0,synthetic=True))
            if self.mode=='callback_failure':raise ValueError('SYNTHETIC_CALLBACK_AFTER_KNOWN_RETURN')
            minimize();observe(dict(stage='PERFORMANCE',status=0,synthetic=True))
        return dict(passed=self.mode!='no_library',original_hard_geometry_passed=True,maximum_slack=.01,maximum_command_domain_violation=0.,commands=[[.05,0.,False]],synthetic_fixture_not_original_NLP=True)
def main():
    assert os.sched_getaffinity(0)=={0};signal.alarm(120);out=S/'FILTER_PEER_SESSION.json';assert not out.exists()
    source={}
    for method,p in PROFILES.items():
        for name in ['peer_contract.py','native_worker.py']+(['proposal_gate.py']if method=='PCBF'else[]):
            path=p['directory']+'/'+name;source[path]=sha(R/path)
        original=ast.parse((R/p['directory']/'native_worker.py').read_text())
        maxima=[n.comparators[0].value for n in ast.walk(original)if isinstance(n,ast.Compare)and isinstance(n.left,ast.Subscript)and isinstance(n.left.slice,ast.Constant)and n.left.slice.value=='maximum_queries'and isinstance(n.comparators[0],ast.Constant)]
        assert maxima==[p['queries']]
        def arithmetic(n):
            if isinstance(n,ast.Constant):assert type(n.value)is int;return n.value
            if isinstance(n,ast.Tuple):return tuple(arithmetic(x)for x in n.elts)
            assert isinstance(n,ast.BinOp)and isinstance(n.op,ast.Mult)
            return arithmetic(n.left)*arithmetic(n.right)
        limits=[arithmetic(n.args[1])for n in ast.walk(original)if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr=='setrlimit'and isinstance(n.args[0],ast.Attribute)and n.args[0].attr=='RLIMIT_FSIZE']
        assert limits==[(p['console'],p['console'])]
    def session(method='PSF',core=None,minimum=lambda:object(),first=None,wall=lambda:1.):
        return FilterSession(method=method,run_id='explicit_fixture',first_input_sha256=first or frame(method)['current']['input_sha256'],source=source,core=core or FixtureCore(),np=None,minimize=minimum,absolute_deadline=2.,monotonic_deadline=2.,wall=wall,mono=lambda:1.)
    rows=[];neg=[]
    def refuse(label,fn):
        try:fn()
        except (AssertionError,ValueError):neg.append(label)
        else:raise AssertionError('NEGATIVE_ACCEPTED:'+label)
    for method in PROFILES:
        s=session(method);first=s.query(raw(frame(method)))
        assert (first['answer']['proposal']is not None)==(method=='PCBF'),'ORIGINAL_METHOD_SLACK_GATE_CHANGED'
        assert first['answer']['work_accounting']['NLP_returns']==2
        assert first['answer']['session_work_accounting']['explicit_minimize_returns']==2
        for i in range(1,PROFILES[method]['queries']):s.query(raw(frame(method,5*i)))
        assert s.core_returns==PROFILES[method]['queries']
        refuse(method+'_query_cap',lambda:s.query(raw(frame(method,5*PROFILES[method]['queries']))))
        assert s.poisoned;rows.append(dict(method=method,synthetic_frames=s.accepted,profile=dict(PROFILES[method]),positive_slack_proposal=first['answer']['proposal']is not None,counts=s.close()['counts']))
    for label,method,f in [('bad_digest','PSF',frame('PSF')),('foreign_method','PSF',frame('PCBF')),('nonzero_initial_PCBF','PCBF',frame('PCBF',5))]:
        if label=='bad_digest':f['request']['request_sha256']='0'*64
        s=session(method);refuse(label,lambda:s.query(raw(f)));assert s.core_attempts==0 and s.poisoned
        refuse(label+'_no_retry',lambda:s.query(raw(frame(method))))
    s=session('PCBF');s.query(raw(frame('PCBF')));refuse('duplicate_PCBF_native',lambda:s.query(raw(frame('PCBF'))))
    s=session('PSF');s.query(raw(frame('PSF')));refuse('nonincreasing_PSF_native',lambda:s.query(raw(frame('PSF'))))
    s=session(first='0'*64);refuse('wrong_first_input',lambda:s.query(raw(frame('PSF'))));assert s.core_attempts==0
    s=session(wall=lambda:3.);refuse('expired_wall',lambda:s.query(raw(frame('PSF'))));assert s.core_attempts==0
    def unknown():raise ValueError('SYNTHETIC_LIBRARY_INFLIGHT')
    s=session(minimum=unknown);refuse('library_raise',lambda:s.query(raw(frame('PSF'))));a=s.close()
    assert a['counts']['explicit_minimize_attempts']==1 and a['counts']['explicit_minimize_returns']==0 and a['counts']['library_return_unknown']and not a['passed']
    s=session(core=FixtureCore('callback_failure'));refuse('callback_after_return',lambda:s.query(raw(frame('PSF'))));b=s.close()
    assert b['counts']['explicit_minimize_returns']==1 and not b['counts']['library_return_unknown']and b['counts']['core_solve_returns']==0
    s=session(core=FixtureCore('no_library'));answer=s.query(raw(frame('PSF')));assert answer['answer']['proposal']is None and s.minimize_attempts==0;s.close()
    refuse('closed_session',lambda:s.query(raw(frame('PSF'))))
    worker=(C/'native_worker.py').read_text();tree=ast.parse(worker);assert isinstance(tree.body[1],ast.Raise)
    compile(worker,str(C/'native_worker.py'),'exec') # Never execute/import.
    result=dict(checks_passed=True,scope='ACTUAL_PEER_SESSION_SOURCE_CONTROL_FIXTURES_NOT_NUMERICAL_OR_RUNTIME_QUALIFICATION',profiles=rows,negative_count=len(neg),negative_labels=neg,
        synthetic_library_raise_counts=a['counts'],synthetic_callback_after_return_counts=b['counts'],
        original_decoder_and_PCBF_proposal_function_bodies_compiled=True,PSF_vs_PCBF_original_gate_difference_retained=True,
        real_worker_compiled_only_denial_before_all_imports=True,
        real_core_solver_nominal_geometry_numpy_scipy_Source_models_render_physics_replay_scientific_audit_calls=0,
        explicit_fake_core_minimize_calls_NOT_original_NLP=True,original_development_query_caps_not_formal_horizon=True,
        full_worker_namespace_context_source_capacity_driver_independent_audit_qualified=False,physical_authorized=False,formal_remaining=48,new_global_credit=0,
        source_SHA256={str(p.relative_to(R)):sha(p)for p in C.iterdir()if p.suffix in('.py','.md')},input_SHA256=dict(source,**{'experiments/v2239_method_local_math_scope/math_scope.py':sha(R/'experiments/v2239_method_local_math_scope/math_scope.py')}),created_unix=time.time())
    output=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(output)<=12288
    with out.open('xb')as f:f.write(output)
    print(json.dumps(dict(checks_passed=True,synthetic_frames=[r['synthetic_frames']for r in rows],negatives=len(neg),real_solver_calls=0)))
if __name__=='__main__':main()
