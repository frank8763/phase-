"""Dormant source integration, not a qualified CPU6 peer or experiment."""
raise RuntimeError('V2240_DORMANT_NO_RUNTIME_CONTEXT_SOURCE_CAPACITY_OR_PEER_QUALIFICATION')
import os,sys,json,time,traceback,resource,importlib.abc
from pathlib import Path
from context import R,O,METHOD,read,native_authority,sha
from experiments.v2239_method_local_math_scope.math_scope import FilterMathPair
from experiments.v2240_filter_peer_session.session import FilterSession,PROFILES

def main():
    assert os.sched_getaffinity(0)=={6}
    authority,source=native_authority()
    out=Path(authority['assignment']['output']);auth=read(out/'FILTER_OPTIMIZER_ADMISSION.json')
    profile=PROFILES[METHOD]
    assert auth['models_authorized']is False and auth['scope']=='FILTER_OPTIMIZER_ONLY'
    assert auth['method']==METHOD and auth['maximum_queries']==profile['queries']
    class Ban(importlib.abc.MetaPathFinder):
        def find_spec(self,n,*args):
            if n.split('.')[0]in {'mujoco','torch','jax','kernel','factory','vehicle','fast_predict','OpenGL'}:raise AssertionError('FILTER_NO_MODEL_PEER:'+n)
    sys.meta_path.insert(0,Ban())
    resource.setrlimit(resource.RLIMIT_AS,(4*1024**3,)*2);resource.setrlimit(resource.RLIMIT_CPU,(3500,3510))
    resource.setrlimit(resource.RLIMIT_FSIZE,(profile['console'],)*2)
    sys.path.insert(0,str(R/'runs/v1491_priest_dependency_target/site'))
    import numpy as np
    from scipy.optimize import minimize
    pair=FilterMathPair(source)
    session=FilterSession(method=METHOD,run_id=auth['run_id'],first_input_sha256=auth['first_input_sha256'],source=source,
        core=pair,np=np,minimize=minimize,absolute_deadline=auth['absolute_deadline_unix'],monotonic_deadline=auth['hard_stop_monotonic'])
    started=time.monotonic();primary=None
    try:
        for raw in iter(lambda:sys.stdin.buffer.readline(1024**2+1),b''):
            reply=session.query(raw)
            print('FILTER_REPLY '+json.dumps(reply,allow_nan=False),flush=True)
    except BaseException as error:
        primary=error;raise
    finally:
        try:
            closed=session.close();closed.update(optimizer_calls=session.core_returns,NLP_returns=session.nlp_observations,
                inflight_unknown=closed['counts']['library_return_unknown'],models=0,internal_optimizer_work=None,wall_s=time.monotonic()-started,
                all_source_SHA_after=all(sha(R/n)==h for n,h in source.items()))
            print('FILTER_CLOSED '+json.dumps(closed,allow_nan=False),flush=True)
        except BaseException as error:
            if primary is None:raise
            print('FILTER_CLOSE_ERROR '+json.dumps(dict(secondary_error=repr(error),primary_error=repr(primary),counts=session.counts())),flush=True)

if __name__=='__main__':
    try:main()
    except BaseException as error:
        print('FILTER_ERROR '+json.dumps(dict(error=repr(error),traceback=traceback.format_exc())),flush=True);raise
