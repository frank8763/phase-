"""Static acceptance-predicate witnesses; no historical function executes."""
import ast
import datetime
import hashlib
import json
import os
from pathlib import Path

R = Path(__file__).resolve().parents[2]
OUT = R / 'runs/v2152_weekend_research_program/ONWARD_CONTRAST_SEMANTICS.json'
PINS = {
 'experiments/v1218_fixed24_current/goal_package/current_goal_source.py': '1822bb0a404608516c28758f08819e63f5f76b3966e994a2f38c1457debf8bdf',
 'experiments/v1646_prefix_audit_scope/transforms.py': '43b46d9af138baf217c1dd00868ec1447c8937170dca67e9db75984a833f1537',
 'experiments/v2182_fairness_mechanism_diagnosis/activation.py': 'ab3a64421f727b575067db6c22d273ee6f7ea009ffbd490b420ca93730f73572',
 'experiments/v2182_fairness_mechanism_diagnosis/mechanism_observer.py': 'ed49297b4b38a84914a6f1fc88ed5923c656f83cd7ec1d0630904438022f7698',
 'runs/v2182_fairness_mechanism_diagnosis/RESULT.json': '9dd8a1936c5ca1d7692503eb3f2fd8a5d7deb3e2ec06ac9ee13995ff92183768',
}


def readout():
    assert os.sched_getaffinity(0) == {0}
    text = {}
    for p, digest in PINS.items():
        raw = (R / p).read_bytes()
        assert len(raw) <= 2097152 and hashlib.sha256(raw).hexdigest() == digest
        text[p] = raw.decode()
    requirements = [
      ('generate', ["rows=compact(c['rows']+result['rows'])", "admission=admit(candidate)",
                    "if not admission['passed']:continue", "if time.monotonic()>=fallback_end:break"]),
      ('transformed', ["prefix_input['goal'] = c['states'][-1,:2].tolist()",
                       'prefix_admission, _ = feedback_preview(prefix_input',
                       'measured_onward_still_required=True', 'prefix_counts_as_whole_arrival=False']),
      ('onward_selection', ["r['prefix_eligible']and r['onward_eligible']"]),
      ('summary', ['composed_feedback_not_prefix_counterfactual',
                   'OBSERVED_EVALUATIONS_ONLY_MISSING_COUNTERFACTUALS_UNKNOWN']),
    ]
    witnesses = []
    for (p, _), (name, tokens) in zip(list(PINS.items())[:4], requirements):
        tree = ast.parse(text[p])
        nodes = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name]
        assert len(nodes) == 1
        node = nodes[0]
        for token in tokens:
            assert token in text[p]
        witnesses.append(dict(path=p, function=name, line=node.lineno,
            end_line=node.end_lineno,
            AST_sha256=hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest(),
            exact_text_witnesses=[dict(text=t, line=text[p][:text[p].index(t)].count('\n')+1) for t in tokens]))
    saved = json.loads(text['runs/v2182_fairness_mechanism_diagnosis/RESULT.json'])
    examples = [p for p in saved['mechanism_pairs'] if p['task_id'] in ['phase_01','phase_02','phase_04']]
    assert len(examples) == 3
    return dict(passed=True, closed=True, scope='STATIC_ONWARD_PREDICATE_SEMANTICS_NOT_RUNTIME_OR_OUTCOME_AUDIT',
        created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        Python_AST_schema=list(ast.FunctionDef._fields), input_sha256=PINS,
        diagnostic_code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        source_witnesses=witnesses, unchanged_saved_examples=examples,
        full_composed_feedback_equals_standalone_prefix_feedback_proven=False,
        acceptance_set_inclusion_proven=False,
        two_flag_ideal_onward_selector_runtime_equivalence_proven=False,
        extra_counterfactual_evaluations=0, old_function_transform_execution=0,
        model_Source_plant_replay_new_independent_audit=0,
        original120_mechanism20_new8_unchanged=True,
        provenance='LOCAL_AFTER_d6dae_SEALED_V2185_NOT_OLD_RELEASE_COVERED')


if __name__ == '__main__':
    assert not OUT.exists()
    try:
        result = readout()
    except Exception as error:
        result = dict(passed=False, closed=True, first_error=repr(error), retry_allowed=False)
    raw = json.dumps(result, separators=(',', ':'), allow_nan=False).encode() + b'\n'
    assert len(raw) <= 8192
    with OUT.open('xb') as stream:
        stream.write(raw)
    print(json.dumps(dict(passed=result['passed'], bytes=len(raw))))
    if not result['passed']:
        raise SystemExit(1)
