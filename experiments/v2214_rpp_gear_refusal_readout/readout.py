"""Canonical outcome scalars plus selected source text; no old code executes."""
import ast
import datetime
import hashlib
import json
import os
from pathlib import Path

R = Path(__file__).resolve().parents[2]
OUT = R / 'runs/v2152_weekend_research_program/RPP_GEAR_REFUSAL_READOUT.json'
CANONICAL = R / 'runs/v2182_fairness_mechanism_diagnosis/RESULT.json'


def execute():
    assert os.sched_getaffinity(0) == {0}, 'CPU0_REQUIRED'
    pins = {}
    read_bytes = 0

    def read(p, expected=None):
        nonlocal read_bytes
        raw = p.read_bytes()
        read_bytes += len(raw)
        assert len(raw) <= 2097152 and read_bytes <= 4*1048576, 'READ_CAP'
        digest = hashlib.sha256(raw).hexdigest()
        if expected is not None:
            assert digest == expected, 'INPUT_SHA:' + str(p.relative_to(R))
        pins[str(p.relative_to(R))] = digest
        return raw

    saved = json.loads(read(CANONICAL, '9dd8a1936c5ca1d7692503eb3f2fd8a5d7deb3e2ec06ac9ee13995ff92183768'))
    selected = [x for x in saved['canonical_rows'] if x['method'] == 'RPP']
    assert len(selected) == 12, 'ALL_TWELVE_REQUIRED'
    rows = []
    for entry in selected:
        v = json.loads(read(R / entry['result_path'], entry['result_sha256']))
        audit = v.get('independent_audit') or {}
        physical = v.get('physical') or {}
        normal = audit.get('normal_native_with_current_admission')
        if 'first_actor_detection' not in physical:
            tick, category = None, 'UNKNOWN_NOT_IN_CANONICAL_RECORD'
        elif physical['first_actor_detection'] is None:
            tick, category = None, 'NO_DETECTION_RECORDED_IN_ACTUAL_PREFIX'
        else:
            tick = physical['first_actor_detection']['native_tick']
            category = ('UNKNOWN_NORMAL_BOUND' if normal is None else
                        'DURING_NORMAL_PREFIX' if tick <= normal else
                        'AFTER_NORMAL_PREFIX_DURING_CLOSURE')
        rows.append(dict(task_id=entry['task_id'], classification=entry['classification'],
            first_error=entry['first_error'], actual_native=v.get('actual_native'),
            own_replay_native=v.get('own_replay_native'),
            normal_native_saved_independent_audit=normal,
            first_actor_detection_native=tick, actor_detection_timing=category,
            physical_goal_distance_m=physical.get('goal_distance_m'),
            independent_prefix_audit_passed=audit.get('passed'),
            physical_fields_present=bool(physical),
            numeric_refused_twist_and_selected_gear_not_recovered=True))
    navigation_path = R / 'experiments/v1990_rpp_unexecuted_output_audit/navigation.py'
    segment_path = R / 'experiments/v1370_overnight_controller_matrix/segments.py'
    nav = read(navigation_path, 'fcefbdd90fbe2d66543a308e7e6503772b26fe1a2c0a1736364ed801bf4734dd').decode()
    segment_text = read(segment_path, 'd6def14be41caafd3abb21eac0f86e163f7e8e4919db71c6f89dafaa36a12da8').decode()
    fn = next(n for n in ast.parse(segment_text).body if isinstance(n, ast.FunctionDef) and n.name == 'direction_allowed')
    returned = next(n for n in fn.body if isinstance(n, ast.Return))
    assert ast.unparse(returned.value) == 'abs(v) < 0.005 or v * gear > 0.0', 'DIRECTION_SOURCE_SEAM'
    assert nav.index("'RPP_RAW_COMMAND_DOMAIN_REFUSED'") < nav.index("'RPP_RAW_COMMAND_GEAR_REFUSED'"), 'SELECTED_GATE_ORDER'
    clean = [x for x in rows if x['classification'] == 'valid_refusal']
    assert len(clean) == 9 and len(rows)-len(clean) == 3, 'CANONICAL_CLASS_COUNTS'
    assert all('RPP_RAW_COMMAND_GEAR_REFUSED' in x['first_error'] for x in clean), 'CLEAN_GEAR_STAGE'
    return dict(passed=True, scope='SAVED_RPP_OUTCOME_CHRONOLOGY_AND_CONDITIONAL_SELECTED_SOURCE_SEMANTICS',
        created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        input_sha256=pins, input_bytes=read_bytes, rows=rows,
        clean_refusals=9, technical=3,
        conditional_gear_rejection_inference='Under selected recorded predicate: abs(v)>=0.005 and v*gear<=0; because |v|>=0.005 and gear is +/-1, the velocity opposes gear. Actual numeric v/w/gear not recovered.',
        source_witness=dict(path=str(segment_path.relative_to(R)), line=fn.lineno, end_line=fn.end_lineno,
            AST_sha256=hashlib.sha256(ast.dump(fn, include_attributes=False).encode()).hexdigest()),
        all12_runtime_alias_dependency_identity_proven=False,
        native_unmodified_RPP_output_inferred=False,
        physical_capability_or_gear_fix_or_causal_failure_explanation=False,
        old_controller_geometry_NLP_models_Source_plant_replay_audit_calls=0,
        original120_mechanism20_new8_unchanged=True,
        provenance='LOCAL_AFTER_V2212_SELECTED_REPORTING_ARCHIVE_NOT_IN_THAT_RELEASE')


if __name__ == '__main__':
    assert not OUT.exists(), 'READOUT_ALREADY_EXISTS'
    try:
        result = execute()
    except Exception as error:
        result = dict(passed=False, first_error=repr(error), retry_allowed=False)
    raw = json.dumps(result, separators=(',', ':'), allow_nan=False).encode()+b'\n'
    assert len(raw) <= 12288, 'RESULT_CAP'
    with OUT.open('xb') as stream:
        stream.write(raw)
    print(json.dumps(dict(passed=result['passed'], bytes=len(raw))))
    if not result['passed']:
        raise SystemExit(1)
