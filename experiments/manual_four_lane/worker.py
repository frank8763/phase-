"""New persistent readonly PSF/PCBF worker, same assigned core as its owner.

Uses the original source-pinned solver equations and PCBF coordinate scaling;
does not invoke any old closed worker main or reuse its old admission/window.
"""
import importlib.abc
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

R = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def main():
    # A production-bound context must be installed by the new namespace entry
    # BEFORE this body. An ambiguous inherited context is not accepted.
    # tools/isolate.py deliberately sets PYTHONPATH to the frozen legacy root.
    # A directly executed worker otherwise sees this directory but cannot
    # import the canonical experiments package. Set the same explicit roots
    # as the isolated owner before loading its source-bound context.
    sys.path[:0] = [str(HERE), str(R/'experiments/v2271_joined_initializer_recording_driver'), str(R)]
    import context
    if Path(context.__file__).absolute() != HERE/'context.py':
        raise ValueError('EXACT_MANUAL_PEER_CONTEXT_REQUIRED')
    from experiments.v2333_manual_four_cpu.resource_policy import install
    install(context.METHOD)
    from experiments.manual_four_lane.peer import cpu
    if Path(context.__file__).absolute().parent != Path(__file__).absolute().parent:
        raise ValueError('NEW_FOUR_LANE_CONTEXT_REQUIRED')
    assigned = cpu()
    authority, files = context.native_authority()
    R, C, METHOD = context.R, context.C, context.METHOD
    auth = context.read(Path(authority['assignment']['output'])/'FILTER_OPTIMIZER_ADMISSION.json')
    if (auth['models_authorized'] is not False or auth['scope'] != 'FILTER_OPTIMIZER_ONLY'
            or auth['method'] != METHOD or auth['run_id'] != authority['assignment']['run_id']
            or auth['maximum_queries'] != 11520):
        raise ValueError('FRESH_FILTER_WORKER_ADMISSION')

    class Ban(importlib.abc.MetaPathFinder):
        def find_spec(self, name, *args):
            if name.split('.')[0] in {'mujoco','torch','jax','kernel','factory','vehicle','fast_predict','OpenGL'}:
                raise ValueError('FILTER_NO_MODEL_PEER:'+name)

    sys.meta_path.insert(0, Ban())
    resource.setrlimit(resource.RLIMIT_AS, (4*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (3500,3510))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2,)*2)
    sys.path.insert(0, str(R/'runs/v1491_priest_dependency_target/site'))
    import numpy as np
    from scipy.optimize import minimize
    scope = context.load('manual_filter_source_scope', C/'filter_scope.py').scope
    decode = context.load('manual_filter_peer_contract', C/'peer_contract.py').decode
    if METHOD == 'PCBF':
        admissible = context.load('manual_pcbf_original_proposal_gate', C/'proposal_gate.py').admissible
        dumps = context.load('manual_pcbf_original_serialization', C/'serialization.py').dumps
    else:
        dumps = json.dumps
        admissible = lambda a: bool(a.get('passed') and a.get('original_hard_geometry_passed')
                                    and a.get('maximum_slack', float('inf')) <= 1e-7)
    calls, last_native, total_returns = 0, None, 0
    start = time.monotonic()
    for raw in iter(lambda: sys.stdin.buffer.readline(1024**2+1), b''):
        if (time.time() >= auth['absolute_deadline_unix']
                or time.monotonic() >= auth['hard_stop_monotonic']
                or os.sched_getaffinity(0) != {assigned} or calls >= 11520):
            raise ValueError('FILTER_WORKER_CLOCK_CPU_COUNT')
        frame, ack = decode(raw, calls, METHOD, auth['run_id'], last_native=last_native)
        current, request = frame['current'], frame['request']
        last_native = current['native']
        if calls == 0 and current['input_sha256'] != auth['first_input_sha256']:
            raise ValueError('FILTER_FIRST_INPUT_CHANGED')
        returns, transforms = [], []
        tick = time.monotonic()

        def observe(value):
            if len(returns) >= 2:
                raise ValueError('FILTER_NLP_RETURN_COUNT')
            returns.append(value)

        with scope(files) as modules:
            minimizer = minimize if METHOD == 'PSF' else modules.scaled.minimizer(np, minimize, transforms.append)
            answer = modules.filter.solve(np, minimizer, request['case'], request['public_known'], METHOD, observe)
        calls += 1
        total_returns += len(returns)
        counts = dict(optimizer_call_attempts=1, optimizer_calls=1, NLP_returns=len(returns),
                      inflight_unknown=False, internal_optimizer_work=None, models=0,
                      wall_s=time.monotonic()-tick)
        proposal = None
        if admissible(answer):
            raw_command = answer['commands'][0]
            v, w, stale = raw_command
            if abs(v) > .1 or abs(w) > abs(v)/1.32+1e-12 or stale:
                raise ValueError('FILTER_UNALTERED_SOLVER_COMMAND_DOMAIN')
            proposal = dict(raw_request=raw_command, input_sha256=current['input_sha256'],
                            method=METHOD, origin_native=request['origin_native'], no_clipping=True,
                            actual_execution_permitted=False)
        value = dict(numerical=answer, returns=returns, coordinate_transforms=transforms,
                     work_accounting=counts, proposal=proposal, physical_authority=False)
        print('FILTER_REPLY '+dumps(dict(passed=True, answer=value, transport_ack=ack), allow_nan=False), flush=True)
    closed = dict(optimizer_calls=calls, NLP_returns=total_returns, inflight_unknown=False, models=0,
                  internal_optimizer_work=None, wall_s=time.monotonic()-start,
                  all_source_SHA_after=all(context.sha(R/n) == h for n,h in files.items()))
    if not closed['all_source_SHA_after']:
        raise ValueError('FILTER_WORKER_SOURCE_CHANGED')
    print('FILTER_CLOSED '+dumps(closed), flush=True)


if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        print('FILTER_ERROR '+json.dumps(dict(error=repr(error), traceback=traceback.format_exc())), flush=True)
        raise
