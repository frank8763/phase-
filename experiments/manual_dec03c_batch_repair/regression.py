"""Exercise the actual failing source seams and preserved measured origin."""
import ast
import copy
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

from experiments.manual_dec03c_batch_repair import changes

R = changes.REPO


def saved_nominal(fixed):
    import numpy as np
    from experiments.manual_four_lane_batch.batch_records import Reader
    from experiments.manual_four_lane_batch.compact_paths import CompactPaths

    out = R/'runs/manual_dec02_matched_priest/assignments/PRIEST/dec02_01/actual'
    result = json.loads((out/'RESULT.json').read_bytes())
    with (out/'BATCH_RECORDS.bin').open('rb') as stream:
        reader = Reader(stream, byte_cap=result['batch_records']['bytes'])
        assert reader.chain.hex() == result['batch_records']['chain_sha256']
        view = CompactPaths(out, reader, numpy=np,
                            fallback_json=lambda p: json.loads(p.read_bytes()),
                            fallback_npz=np.load,
                            fallback_sha=lambda p: sha256(p.read_bytes()).hexdigest())
        previous = view.read_json(out/'FILTER_QUERY_0669_INPUT.json')
        packet = view.read_json(out/'cycle_003350_origin.json')['receipt']['packet']
        path = R/'experiments/v2271_joined_initializer_recording_driver/nominal.py'
        raw = path.read_bytes()
        scope = {}
        exec(compile(changes.nominal(raw) if fixed else raw, str(path), 'exec'), scope)
        selected = scope['reanchor'](packet, previous['selected'])
        value = scope['command'](packet, selected)
        assert abs(value['request'][1]) <= .08/1.32 + 1e-12
        assert value['domain_projection_applied'] and value['raw_curvature'] > 1/1.32
        before = view.read_json(out/'cycle_003345_origin.json')['receipt']['packet']
        old_scope = {}
        exec(compile(raw, str(path), 'exec'), old_scope)
        old = old_scope['command'](before, previous['selected'])
        new = scope['command'](before, previous['selected'])
        assert old['request'] == new['request'] and not new['domain_projection_applied']
        return dict(native=3350, measured_origin_sha256=sha256(json.dumps(packet, sort_keys=True).encode()).hexdigest(),
                    raw_curvature=value['raw_curvature'], bounded_request=value['request'],
                    previous_admissible_command_exact=True)


def comparator(fixed):
    path = R/'experiments/manual_native_prediction_verification/verify.py'
    raw = changes.fresh_origin(path.read_bytes()) if fixed else path.read_bytes()
    tree = ast.parse(raw)
    branch, = [n for n in ast.walk(tree) if isinstance(n, ast.If)
               and ast.unparse(n.test) == "lead and method == 'PSF'"]
    reference = {'passed': True, 'native': 2205}
    arrays = {name: name for name in ('states', 'controls', 'memory', 'requests')}
    calls = []
    def prove(*_):
        calls.append('independent_python_reference')
        return reference, 'states', 'controls', 'memory'
    service = SimpleNamespace(recipe=SimpleNamespace(array_identity=lambda v: v))
    np = SimpleNamespace(asarray=lambda *args, **kwargs: 'requests')
    root = R/'runs/manual_dec02_matched_psf_observer'
    scope = dict(root=root, origin=root/'qualification/PSF/actual', lead=5, method='PSF',
                 reference=reference, saved={'origin_packet': {}}, response=SimpleNamespace(prove=prove),
                 q=SimpleNamespace(np=np), setup={}, packet={}, request=[], task={'goal_xy': [4., -2.]},
                 causal=None, service=service, arrays=arrays, old_sha_checks=0, os=os)
    function = ast.parse('def exercise():\n    pass\n').body[0]
    function.args.args = [ast.arg(arg=name) for name in scope]
    function.body = [copy.deepcopy(branch), ast.Return(value=ast.Name(id='old_sha_checks', ctx=ast.Load()))]
    namespace = {}
    module = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
    exec(compile(module, str(path), 'exec'), namespace)
    checked = namespace['exercise'](**scope)
    assert calls == ['independent_python_reference'] and checked == 1
    return dict(actual_source_branch_exercised=True, fixture='fresh origin without historical prediction arrays',
                real_numerical_predictor_calls=0)


def canary_regression():
    import numpy as np
    from experiments.manual_dec03c_batch_repair.canary import compare

    proof = dict(passed=True, checks={'clearance': True}, original_whole_checks={'goal_upper': False},
                 required_raw_m=.24353421020226934, origin_packet={}, causal_source=None, native=2200,
                 minimum_raw_m=.4, terminal_full_cycle_raw_m=.4, original_goal_upper_m=8.)
    native = {name: np.zeros(shape, dtype='<f8') for name, shape in
              [('states', (2201, 8)), ('controls', (2200, 4)), ('memory', (2201, 5)), ('requests', (2200, 3))]}
    python = {name: a.copy() for name, a in native.items()}
    python['states'][1, 0] = 1e-15
    evaluated = dict(proof)
    service = SimpleNamespace(np=np, q=None, setup={}, task_goal=[4., -2.],
                              native=SimpleNamespace(evaluate=lambda *args: (evaluated, None, None, None)))
    answer = compare(service, proof, native, python)
    assert native['states'].tobytes() != python['states'].tobytes()
    python['states'][1, 0] = 2e-8
    try:
        compare(service, proof, native, python)
    except ValueError as error:
        assert str(error) == 'FRESH_CANARY_ORIGINAL_NUMERICAL_TOLERANCE'
    else:
        raise AssertionError('CANARY_ACCEPTED_EXCESS_NUMERICAL_ERROR')
    python['states'][1, 0] = 1e-15
    evaluated['checks'] = {'clearance': False}
    try:
        compare(service, proof, native, python)
    except ValueError as error:
        assert str(error) == 'FRESH_CANARY_ORIGINAL_SAFETY_PREDICATE'
    else:
        raise AssertionError('CANARY_ACCEPTED_CHANGED_SAFETY_PREDICATE')
    return dict(answer, excessive_error_and_changed_predicate_rejected=True,
                real_numerical_predictor_calls=0)


def run(fixed):
    assert os.sched_getaffinity(0) <= {0, 1, 3}
    report = {}
    for name, fn in [('psf_origin', comparator), ('priest_nominal', saved_nominal)]:
        try:
            report[name] = fn(fixed)
        except (AssertionError, KeyError) as error:
            report[name] = {'reproduced_failure': repr(error)}
            if fixed:
                raise
    if fixed:
        changes.bodies()
        report['canary'] = canary_regression()
    else:
        assert all('reproduced_failure' in v for v in report.values())
    return dict(fixed=fixed, software_only=True, new_vehicle_steps=0, results=report)


if __name__ == '__main__':
    print(json.dumps(run(sys.argv[1:] == ['fixed']), sort_keys=True))
