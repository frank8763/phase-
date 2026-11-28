"""Finite source-bound filter peer session; physical execution remains external."""
import ast,copy,hashlib,json,math,time
from pathlib import Path
R=Path(__file__).resolve().parents[2]
PROFILES={'PSF':dict(directory='experiments/v2151_psf_wrapper_identity_binding',queries=2500,console=1048576),
          'PCBF':dict(directory='experiments/v2141_pcbf_progress_scope',queries=250,console=4194304)}

def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def bound(path,source):
    p=R/path;raw=p.read_bytes();assert not p.is_symlink()and len(raw)<65536
    assert hashlib.sha256(raw).hexdigest()==source.get(path),'PEER_FUNCTION_SOURCE'
    return raw
def function(path,name,source,env):
    raw=bound(path,source);nodes=[n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)and n.name==name];assert len(nodes)==1
    scope=dict(env);exec(compile(ast.Module(body=nodes,type_ignores=[]),str(R/path),'exec'),scope);return scope[name]

class FilterSession:
    def __init__(self,*,method,run_id,first_input_sha256,source,core,np,minimize,absolute_deadline,monotonic_deadline,wall=time.time,mono=time.monotonic):
        assert method in PROFILES and type(run_id)is str and run_id
        assert type(first_input_sha256)is str and len(first_input_sha256)==64
        self.method=method;self.run=run_id;self.first=first_input_sha256;self.source=dict(source)
        self.profile=dict(PROFILES[method]);self.core=core;self.np=np;self.minimize=minimize
        self.wall=wall;self.mono=mono;self.deadline=absolute_deadline;self.mdeadline=monotonic_deadline
        directory=self.profile['directory'];self.paths=[directory+'/peer_contract.py']
        self.decode=function(self.paths[0],'decode',source,dict(json=json,hashlib=hashlib,digest=digest,MAX_QUERIES=self.profile['queries']))
        self.admissible=None
        if method=='PCBF':
            self.paths.append(directory+'/proposal_gate.py');self.admissible=function(self.paths[-1],'admissible',source,dict(math=math))
        self.raw={p:bound(p,source)for p in self.paths}
        self.accepted=0;self.core_attempts=0;self.core_returns=0;self.minimize_attempts=0;self.minimize_returns=0;self.nlp_observations=0
        self.last_native=None;self.poisoned=False;self.active=None;self.closed=False;self.first_error=None

    def counts(self):
        return dict(accepted_frames=self.accepted,core_solve_attempts=self.core_attempts,core_solve_returns=self.core_returns,
            explicit_minimize_attempts=self.minimize_attempts,explicit_minimize_returns=self.minimize_returns,
            returned_NLP_observations=self.nlp_observations,inflight=self.active,
            library_return_unknown=self.active=='MINIMIZE_INFLIGHT_UNKNOWN',internal_optimizer_work=None,physical_models=0)

    def query(self,raw):
        assert not self.closed and not self.poisoned
        self.poisoned=True
        try:
            assert self.wall()<self.deadline and self.mono()<self.mdeadline,'FILTER_ORIGINAL_PEER_CLOCK'
            assert self.accepted<self.profile['queries']
            assert all(bound(p,self.source)==b for p,b in self.raw.items())
            args=(raw,self.accepted,self.method,self.run)
            frame,ack=self.decode(*args,last_native=self.last_native)if self.method=='PSF'else self.decode(*args)
            current=frame['current'];request=frame['request']
            if self.accepted==0:assert current['input_sha256']==self.first,'FIRST_FRAME_SOURCE_IDENTITY'
            self.accepted+=1;self.last_native=current['native'];observed=[];tick=self.mono()
            def observe(value):
                assert len(observed)<2,'ORIGINAL_MAX_TWO_NLP_RETURNS'
                observed.append(copy.deepcopy(value));self.nlp_observations+=1
            def counted_minimize(*a,**kw):
                self.minimize_attempts+=1;self.active='MINIMIZE_INFLIGHT_UNKNOWN'
                value=self.minimize(*a,**kw)
                # A later original observe/copy/output exception cannot erase
                # the already returned library call.
                self.minimize_returns+=1;self.active='CORE_AFTER_KNOWN_MINIMIZE_RETURN'
                return value
            self.core_attempts+=1;self.active='CORE_BEFORE_MINIMIZE'
            answer=self.core.solve(self.method,self.np,counted_minimize,request['case'],request['public_known'],observe)
            self.core_returns+=1;self.active=None
            allowed=self.admissible(answer)if self.method=='PCBF'else bool(answer.get('passed')and answer.get('original_hard_geometry_passed')and answer.get('maximum_slack',float('inf'))<=1e-7)
            proposal=None
            if allowed:
                command=answer['commands'][0];v,w,stale=command
                assert abs(v)<=.1 and abs(w)<=abs(v)/1.32+1e-12 and not stale
                proposal=dict(raw_request=copy.deepcopy(command),input_sha256=current['input_sha256'],method=self.method,
                    origin_native=request['origin_native'],no_clipping=True,actual_execution_permitted=False)
                if self.method=='PCBF':proposal.update(prediction_maximum_slack=answer.get('maximum_slack'),ideal_future_hard_geometry_passed=answer.get('original_hard_geometry_passed'),original_physical_shadow_and_admission_required=True)
            original_work=dict(optimizer_call_attempts=1,optimizer_calls=1,NLP_returns=len(observed),inflight_unknown=False,internal_optimizer_work=None,models=0,wall_s=self.mono()-tick)
            reply=dict(passed=True,answer=dict(numerical=answer,returns=observed,work_accounting=original_work,session_work_accounting=self.counts(),proposal=proposal,physical_authority=False),transport_ack=ack)
            json.dumps(reply,allow_nan=False) # Output encoding errors poison.
            self.poisoned=False;return reply
        except BaseException as error:
            self.first_error=repr(error);raise

    def close(self):
        assert not self.closed;self.closed=True
        return dict(closed=True,passed=not self.poisoned,first_error=self.first_error,method=self.method,run_id=self.run,
                    counts=self.counts(),all_source_SHA_after=all(bound(p,self.source)==b for p,b in self.raw.items()),physical_authorized=False)
