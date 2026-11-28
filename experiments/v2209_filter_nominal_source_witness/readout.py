"""Selected local source comparison only, no historical module execution."""
import ast
import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path

R = Path(__file__).resolve().parents[2]
P = R / 'runs/v2152_weekend_research_program/FILTER_NOMINAL_SOURCE_WITNESS.json'
ROOTS = ['experiments/v2151_psf_wrapper_identity_binding',
         'experiments/v2141_pcbf_progress_scope']
FILES = ['nominal.py', 'current_request.py', 'request.py', 'geometry.py',
         'kinematics.py', 'filter.py', 'navigation.py', 'context.py']


def check():
    assert os.sched_getaffinity(0) == {0}
    values = {}
    pins = {}
    for root in ROOTS:
        for name in FILES:
            path = root + '/' + name
            raw = (R / path).read_bytes()
            assert len(raw) <= 65536
            pins[path] = hashlib.sha256(raw).hexdigest()
            values[path] = raw.decode()
    pairs = []
    for name in FILES:
        a, b = [values[root + '/' + name] for root in ROOTS]
        pairs.append(dict(name=name, bytes_same=a == b))
    assert [x['name'] for x in pairs if x['bytes_same']] == [
        'nominal.py', 'request.py', 'geometry.py', 'kinematics.py']
    witnesses = []
    for root in ROOTS:
        text = values[root + '/nominal.py']
        tree = ast.parse(text)
        assert 'SPEED=.08;LOOKAHEAD=.6;KMAX=1/1.32' in text
        for name in ['command', 'reanchor']:
            node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
            witnesses.append(dict(path=root + '/nominal.py', function=name,
                line=node.lineno, end_line=node.end_lineno,
                AST_sha256=hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()))
    differences = {}
    for name in ['current_request.py', 'filter.py']:
        a, b = [values[root + '/' + name].splitlines() for root in ROOTS]
        changed = [x for x in difflib.ndiff(a, b) if x.startswith(('- ', '+ '))]
        assert len(changed) == 2
        differences[name] = changed
    assert '<57800' in differences['current_request.py'][0]
    assert '<1250' in differences['current_request.py'][1]
    assert 'np.maximum(initial,0.)+.01' in differences['filter.py'][0]
    assert 'np.maximum(initial,0.)]' in differences['filter.py'][1]
    for root, method in zip(ROOTS, ['PSF', 'PCBF']):
        assert "assert METHOD=='" + method + "'" in values[root + '/context.py']
        tree = ast.parse(values[root + '/filter.py'])
        solve = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'solve')
        branch = next(n for n in solve.body if isinstance(n, ast.If) and ast.unparse(n.test) == "kind == 'PCBF'")
        assert any(isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'z' for t in n.targets) for n in branch.body)
    assert 'MAX_QUERIES=2500' in values[ROOTS[0] + '/navigation.py']
    assert 'range(20)' in values[ROOTS[1] + '/navigation.py']
    return dict(passed=True, closed=True, scope='SELECTED_LOCAL_SOURCE_ONLY_NOT_REALIZED_NOMINAL_OR_RUNTIME_FAIRNESS',
        created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        files_sha256=pins, byte_comparisons=pairs, nominal_function_witnesses=witnesses,
        exact_PSF_minus_PCBF_plus_differences=differences,
        source_branch_note='The changed auxiliary initializer is inside kind==PCBF, while selected PSF context requires METHOD==PSF; no numerical effect claim.',
        navigation_scope_note='PSF exposed whole-route attempt versus PCBF twenty-cycle component; outcomes not matched.',
        realized_inputs_nominal_values_routes_equal_proven=False,
        complete_dependency_runtime_closure_proven=False,
        nominal_only_physical_arm_executed=False,
        historical_functions_NLP_model_Source_plant_replay_audit_calls=0,
        original120_mechanism20_new8_unchanged=True,
        provenance='LOCAL_AFTER_d6dae_SEALED_V2185_NOT_OLD_RELEASE_COVERED')


if __name__ == '__main__':
    assert not P.exists()
    try:
        result = check()
    except Exception as error:
        result = dict(passed=False, closed=True, first_error=repr(error), retry_allowed=False)
    raw = json.dumps(result, separators=(',', ':'), allow_nan=False).encode() + b'\n'
    assert len(raw) <= 8192
    with P.open('xb') as stream:
        stream.write(raw)
    print(json.dumps(dict(passed=result['passed'], bytes=len(raw))))
    if not result['passed']:
        raise SystemExit(1)
