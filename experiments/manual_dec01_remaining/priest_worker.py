"""Read-only CPU3 worker for the adapted author PRIEST controller."""

from hashlib import sha256
from importlib.abc import MetaPathFinder
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace


REPO = Path(__file__).resolve().parents[2]
PROJECTION_SCOPE = 'FRESH_AUTHOR_PRIEST_ORIENTATION_POSTPROJECTION_ONLY'
WIRE_LIMIT = 1024**2


class NoVehicleImports(MetaPathFinder):
    def find_spec(self, name, *_):
        if name.split('.')[0] in {'mujoco', 'torch', 'kernel', 'factory', 'vehicle', 'fast_predict', 'OpenGL'}:
            raise ValueError('PRIEST_FORMAL_MODEL_FREE_PEER:' + name)


def output(type_, value):
    line = 'FILTER_'+type_+' '+json.dumps(value, allow_nan=False, separators=(',', ':'))
    if type_ == 'REPLY':
        from experiments.manual_dec01_remaining.priest_transport import REPLY_BYTES
        if len(line.encode())+1 > REPLY_BYTES:
            raise ValueError('PRIEST_FORMAL_REPLY_RECORD_LIMIT')
    print(line, flush=True)


def serve(context, source, grant):
    from experiments.manual_dec01_remaining import priest_online
    from experiments.manual_dec01_remaining.priest_transport import cpu, projection_input_receipt, selected_port
    from experiments.manual_four_lane import priest_author_qualification as original
    from experiments.manual_four_lane.priest_projection import digest
    from experiments.manual_four_lane.navigation import MAX_QUERIES
    from experiments.v1487_priest_optimizer_contract.cpu_source import prepare_cpu_source
    from experiments.v2333_manual_four_cpu.resource_policy import report

    cpu()
    identity = selected_port(source)
    original.check_dependencies()
    sys.path.insert(0, str(original.DEPS/'site'))
    sys.meta_path.insert(0, NoVehicleImports())
    import jax
    import jax.numpy as jnp
    import numpy as np
    from scipy.optimize import minimize

    devices = jax.devices()
    if not jax.config.x64_enabled or len(devices) != 1 or devices[0].platform != 'cpu':
        raise ValueError('PRIEST_FORMAL_EXACT_CPU_X64_BACKEND')
    port = prepare_cpu_source()
    original.load('bernstein_coeff_order10_arbitinterval', original.ARCHIVED/'bernstein_coeff_order10_arbitinterval.py')
    module = type(sys)('manual_priest_formal_author')
    module.__file__ = str(original.ARCHIVED/'mpc_non_dy.py')
    sys.modules[module.__name__] = module
    exec(compile(port['source'], module.__file__, 'exec', dont_inherit=True), vars(module))
    kernel = SimpleNamespace(module=module, **identity)
    from experiments.manual_dec01_remaining.priest_departure import NIGHT_AUTHORIZATION
    stable = None
    if NIGHT_AUTHORIZATION in source:
        from experiments.manual_dec01_memory.solver_identity import AuthorKernel
        stable = AuthorKernel(kernel, jax.clear_caches)
    runner = priest_online.author_runner(original.HERE/'priest_author.py')
    count, last_native = 0, -1
    nlp_returns = 0
    for raw in iter(lambda:sys.stdin.buffer.readline(WIRE_LIMIT+1), b''):
        start = time.monotonic()
        if count >= MAX_QUERIES or len(raw) > WIRE_LIMIT or not raw.endswith(b'\n'):
            raise ValueError('PRIEST_FORMAL_FRAME_COUNT_OR_SIZE')
        message = json.loads(raw)
        ack = priest_online.frame_ack(message)
        current = message['frame']['current']
        if (ack['sequence'] != count or ack['sha256'] != sha256(raw).hexdigest()
                or current['run_id'] != grant['run_id'] or current['native'] <= last_native
                or (count == 0 and current['input_sha256'] != grant['first_input_sha256'])):
            raise ValueError('PRIEST_FORMAL_FRAME_IDENTITY')
        request = message['bundle']['author']
        wall, mono = time.time(), time.monotonic()
        authority = dict(scope=grant['scope'], models_authorized=False,
            absolute_deadline_unix=min(grant['absolute_deadline_unix'], wall+600),
            hard_stop_monotonic=min(grant['hard_stop_monotonic'], mono+600),
            input_sha256=request['input_sha256'], request_sha256=request['request_sha256'],
            kernel_source_sha256=identity['ported_sha256'])

        def check_clock():
            cpu()
            if time.time() >= authority['absolute_deadline_unix'] or time.monotonic() >= authority['hard_stop_monotonic']:
                raise TimeoutError('PRIEST_FORMAL_QUERY_EXPIRED')

        def verify_author(value, origin, sent):
            check_clock()
            if value != authority or origin != message['bundle']['current'] or sent != request:
                raise ValueError('PRIEST_FORMAL_AUTHOR_ORIGIN')

        stages, evidence = [], {}

        def record(name, value):
            if name in evidence:
                raise ValueError('PRIEST_FORMAL_DUPLICATE_EVIDENCE')
            evidence[name] = projection_input_receipt(value) if name == 'PROJECTION_INPUT.json' else value

        def record_stage(row):
            stages.append(row)
            output('PRIEST_WORK', dict(sequence=count, **row))

        check_clock()
        budget = original.work_budget(authority, record_stage)
        projection_request = message['bundle']['projection']
        projection_authority = dict(scope=PROJECTION_SCOPE, models_authorized=False,
            actual_remote_source_verified=True, maximum_projection_calls=1,
            implementation_sha256=source['experiments/manual_four_lane/priest_projection.py'],
            input_sha256=digest(projection_request), deadline_unix=authority['absolute_deadline_unix'])
        answer = priest_online.solve(message, expected_sequence=count, source=source,
            port=identity, kernel=stable.for_request(request) if stable is not None else kernel, jnp=jnp, jax=jax, np=np, minimize=minimize,
            load=original.load, author=runner, budget=budget, author_authority=authority,
            verify_author=verify_author, projection_authority=lambda: projection_authority, record=record)
        check_clock()
        report()
        # The auditor restores the exact projection input from the request,
        # author coefficients and initial vector using the retained digest.
        reply = dict(reply=answer, evidence=evidence, stages=stages, wall_s=time.monotonic()-start)
        raw_projection = evidence['PROJECTION_RAW_RETURN.json']
        if raw_projection['calls'] != 1 or answer['projection']['projection_calls'] != 1:
            raise ValueError('PRIEST_FORMAL_PROJECTION_RETURN_ACCOUNTING')
        output('REPLY', dict(passed=True, answer=reply, transport_ack=ack))
        nlp_returns += raw_projection['calls']
        count += 1
        last_native = current['native']
    unchanged = all(context.sha(REPO/name) == expected for name, expected in source.items())
    if not unchanged:
        raise ValueError('PRIEST_FORMAL_PEER_SOURCE_CHANGED')
    output('CLOSED', dict(optimizer_calls=count, projection_calls=nlp_returns, NLP_returns=nlp_returns,
                          all_source_SHA_after=True, inflight_unknown=False, models=0))


def main():
    sys.path[:0] = [str(REPO/'experiments/manual_four_lane'),
                    str(REPO/'experiments/v2271_joined_initializer_recording_driver'), str(REPO)]
    import context
    from experiments.manual_dec01_remaining.priest_transport import SCOPE, cpu
    from experiments.manual_four_lane.native_affinity import install as seal
    from experiments.v2333_manual_four_cpu.resource_policy import install

    install('PRIEST')
    seal()
    cpu()
    authority, source = context.native_authority()
    grant = context.read(Path(authority['assignment']['output'])/'FILTER_OPTIMIZER_ADMISSION.json')
    if (grant['scope'] != SCOPE or grant['models_authorized'] is not False
            or grant['method'] != 'PRIEST' or grant['run_id'] != authority['assignment']['run_id']
            or grant['maximum_queries'] != 11520):
        raise ValueError('PRIEST_FORMAL_REAL_OWNER_AND_SCOPE_REQUIRED')
    serve(context, source, grant)


if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        import traceback
        output('ERROR', dict(error=repr(error), traceback=traceback.format_exc()))
        raise
