"""One recovered static-start author query and one orientation projection."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
ARCHIVED = ROOT / 'runs/v1484_baseline_disposition_priest/upstream/priest/src'
DEPS = ROOT / 'runs/v1491_priest_dependency_target'
INDEX = DEPS / 'EXTRACTED_INDEX.json'
RECOVERY = ROOT / 'runs/v1490_priest_dependency_recovery/RECOVERY_CHAIN.json'
OLD_WORK = ROOT / 'experiments/v2121_priest_geometric_vehicle/work_budget.py'
SCOPE = 'PRIEST_ADAPTED_REAL_STATIC_START_CEM_AND_PROJECTION_ONLY'
sha = lambda raw: hashlib.sha256(raw).hexdigest()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def check_dependencies():
    extracted = json.loads(INDEX.read_bytes())
    proof = json.loads(RECOVERY.read_bytes())
    if (not proof['passed'] or not proof['all5raw_wheels_present_in_remote_delta']
            or proof['extract_index_sha256'] != sha(INDEX.read_bytes())
            or proof['remote_proof_sha256'] != extracted['remote_recovery_proof_sha256']):
        raise ValueError('PRIEST_RECOVERED_DEPENDENCY_PROOF_CHANGED')
    for row in extracted['files']:
        path = ROOT / row['path']
        if (not path.resolve().is_relative_to(DEPS/'site') or path.is_symlink()
                or path.stat().st_size != row['bytes']):
            raise ValueError('PRIEST_DEPENDENCY_FILE_OR_LOCATION')
        h = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024**2), b''):
                h.update(block)
        if h.hexdigest() != row['sha256']:
            raise ValueError('PRIEST_DEPENDENCY_BYTES_CHANGED:' + row['path'])
    return len(extracted['files'])


def work_budget(authority, record):
    raw = OLD_WORK.read_bytes()
    if sha(raw) != '859228b60c49b6c0d519ec40fb78352893c28044ef2c62ff5ad7c86e5e61f04a':
        raise ValueError('PRIEST_EXACT_AUTHOR_WORK_LEDGER_CHANGED')
    raw = raw.replace(b'sorted(os.sched_getaffinity(0))==[6]', b'os.sched_getaffinity(0)=={3}', 1)
    scope = {}
    exec(compile(raw, str(OLD_WORK), 'exec', dont_inherit=True), scope)
    return scope['WorkBudget'](receipt=record, absolute_deadline_unix=authority['absolute_deadline_unix'],
                               hard_stop_monotonic=authority['hard_stop_monotonic'])


def run(source):
    from experiments.v2333_manual_four_cpu.resource_policy import install, report
    from experiments.manual_four_lane.native_affinity import install as seal
    from experiments.v2334_four_lane_io.entry_support import receive, verify

    install('PRIEST')
    seal()
    locks, identity = receive('PRIEST')
    owned = source / 'qualification/PRIEST'
    output = owned / 'actual'
    frozen_path = source / 'PRIEST_SOURCE.json'
    raw = frozen_path.read_bytes()
    frozen = json.loads(raw)
    recovery = json.loads((source/'ACTUAL_INPUT_RECOVERY.json').read_bytes())
    authority = json.loads((owned/'APPROVAL.json').read_bytes())
    once = json.loads((owned/'ONCE.json').read_bytes())

    def check_clock():
        if (time.time() >= authority['absolute_deadline_unix']
                or time.monotonic() >= authority['hard_stop_monotonic']):
            raise TimeoutError('PRIEST_ORIGINAL_ONE_QUERY_WINDOW')

    if (frozen['scope'] != SCOPE or recovery['scope'] != SCOPE
            or recovery['source_sha256'] != sha(raw) or not recovery['all_actual_Git_block_member_whole_index_SHA']
            or authority['scope'] != SCOPE or authority['models_authorized'] is not False
            or authority['source_sha256'] != sha(raw) or authority['boot_id'] != identity['boot_id']
            or once['source_sha256'] != sha(raw) or once['attempts'] != 1):
        raise ValueError('PRIEST_NEW_SOURCE_AND_ONCE_REQUIRED')
    check_clock()
    def pinned(name):
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError('PRIEST_INPUT_OUTSIDE_PHASE')
        data = path.read_bytes()
        if sha(data) != frozen['files'][name]:
            raise ValueError('PRIEST_NEW_SOURCE_CHANGED:' + name)
        return data

    result = dict(scope=SCOPE, passed=False, models=0, physical_native=0, replay_native=0,
                  formal48=0, optimizer_calls=0, projection_calls=0, namespace=identity,
                  source_sha256=sha(raw))
    charged = 0

    def save(name, value):
        nonlocal charged
        data = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
        charged += len(data) + 4096
        if charged > 1024**2:
            raise ValueError('PRIEST_COMPLETE_OUTPUT_1MIB')
        with (output/name).open('xb') as stream:
            if stream.write(data) != len(data):
                raise OSError('PRIEST_SHORT_WRITE')
            stream.flush()
            os.fsync(stream.fileno())

    def timed_out(*_):
        raise TimeoutError('PRIEST_EXPIRED_ORIGINAL_WORKER_WINDOW')

    signal.signal(signal.SIGALRM, timed_out)
    signal.setitimer(signal.ITIMER_REAL, max(.01, authority['absolute_deadline_unix']-time.time()))
    budget = None
    try:
        for file in frozen['files']:
            pinned(file)
        from experiments.manual_four_lane.priest_author import author_call_body, common_static_start
        from experiments.manual_four_lane.priest_projection import digest, project
        from experiments.v1487_priest_optimizer_contract.cpu_source import prepare_cpu_source
        port = prepare_cpu_source()
        inputs = common_static_start(json.loads(pinned(frozen['frame'])), json.loads(pinned(frozen['route'])),
                                     {k: port[k] for k in ('author_sha256','ported_sha256')})
        if digest(inputs) != frozen['request_bundle_sha256']:
            raise ValueError('PRIEST_COMMON_REQUEST_CHANGED')
        save('ACTUAL_REQUESTS.json', inputs)
        count = check_dependencies()
        result.update(previous_recovered_dependency_files_checked=count)
        sys.path.insert(0, str(DEPS/'site'))
        from importlib.abc import MetaPathFinder

        class NoOriginalVehicle(MetaPathFinder):
            def find_spec(self, name, *_):
                if name.split('.')[0] in {'mujoco','torch','kernel','factory','vehicle','fast_predict','OpenGL'}:
                    raise ValueError('PRIEST_MATH_ONLY:' + name)

        sys.meta_path.insert(0, NoOriginalVehicle())
        import jax
        import jax.numpy as jnp
        import numpy as np
        from scipy.optimize import minimize

        devices = jax.devices()
        if not jax.config.x64_enabled or len(devices) != 1 or devices[0].platform != 'cpu':
            raise ValueError('PRIEST_EXACT_CPU_X64_BACKEND_REQUIRED')
        result['before_author_resources'] = report()
        load('bernstein_coeff_order10_arbitinterval', ARCHIVED/'bernstein_coeff_order10_arbitinterval.py')
        from types import ModuleType
        module = ModuleType('manual_priest_cpu_author')
        module.__file__ = str(ARCHIVED/'mpc_non_dy.py')
        sys.modules[module.__name__] = module
        exec(compile(port['source'], module.__file__, 'exec', dont_inherit=True), vars(module))
        build = dict(__file__=str(OLD_WORK))
        exec(compile(author_call_body(), str(HERE/'priest_author.py'), 'exec', dont_inherit=True), build)

        def verify_fresh(value, current, request):
            verify(locks)
            check_clock()
            if (value != authority or current != inputs['current'] or request != inputs['author']
                    or value['input_sha256'] != request['input_sha256']
                    or value['request_sha256'] != request['request_sha256']):
                raise ValueError('PRIEST_EXACT_FRESH_MATH_AUTHORITY')

        stages = []
        def record_stage(row):
            stages.append(row)
            save(f'AUTHOR_WORK_{len(stages):02d}.json', row)

        budget = work_budget(authority, record_stage)
        kernel = SimpleNamespace(module=module, author_sha256=port['author_sha256'],
                                 ported_sha256=port['ported_sha256'])
        answer = build['run'](inputs['author'], current=inputs['current'], kernel=kernel, jnp=jnp,
                              jax=jax, np=np, budget=budget, authority=authority, verify_fresh=verify_fresh)
        save('AUTHOR_RETURN.json', answer)
        check_clock()
        result['after_author_resources'] = report()
        projection_authority = dict(scope='FRESH_AUTHOR_PRIEST_ORIENTATION_POSTPROJECTION_ONLY',
                                    models_authorized=False, actual_remote_source_verified=True,
                                    maximum_projection_calls=1, implementation_sha256=sha((HERE/'priest_projection.py').read_bytes()),
                                    input_sha256=digest(inputs['projection']), deadline_unix=authority['absolute_deadline_unix'])
        projected = project(inputs['projection'], answer['candidate']['reply'], np=np, minimize=minimize,
                            load=load, admission=lambda: projection_authority, record=save)
        result.update(projected=projected, passed=bool(projected['passed']))
    except BaseException as error:
        import traceback
        result.update(first_error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if budget is not None:
            result.update(author_work=budget.counts, optimizer_calls=budget.counts['optimizer_calls'])
        result['projection_calls'] = int((output/'PROJECTION_ATTEMPT.json').exists())
        result.update(closed=True, whole_vehicle_qualified=False)
        save('RESULT.json', result)
        for fd in locks:
            os.close(fd)
    print(json.dumps({k: result.get(k) for k in ('scope','passed','optimizer_calls','projection_calls','first_error')}), flush=True)
    return int(not result['passed'])


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    raise SystemExit(run(parser.parse_args().source))
