"""Canonical scalar-field census; no source or physical audit is executed."""
import collections
import datetime
import hashlib
import json
import os
from pathlib import Path

R = Path(__file__).resolve().parents[2]
CANONICAL = R / 'runs/v2182_fairness_mechanism_diagnosis/RESULT.json'
OUT = R / 'runs/v2152_weekend_research_program/ACTOR_EXPOSURE_READOUT.json'


def execute():
    assert os.sched_getaffinity(0) == {0}, 'CPU0_REQUIRED'
    pins = {}
    total = 0

    def read(p, expected):
        nonlocal total
        raw = p.read_bytes()
        total += len(raw)
        assert len(raw) <= 2097152 and total <= 4*1048576, 'INPUT_CAP'
        digest = hashlib.sha256(raw).hexdigest()
        assert digest == expected, 'INPUT_SHA:' + str(p.relative_to(R))
        pins[str(p.relative_to(R))] = digest
        return json.loads(raw)

    source = read(CANONICAL, '9dd8a1936c5ca1d7692503eb3f2fd8a5d7deb3e2ec06ac9ee13995ff92183768')
    assert len(source['canonical_rows']) == 72, 'CANONICAL72'
    rows = []
    grouped = collections.defaultdict(collections.Counter)
    all_counts = collections.Counter()
    clean_comparator_counts = collections.Counter()
    class_counts = collections.Counter()
    for i, item in enumerate(source['canonical_rows']):
        value = read(R / item['result_path'], item['result_sha256'])
        physical = value.get('physical') or {}
        audit = value.get('independent_audit') or {}
        normal = audit.get('normal_native_with_current_admission')
        tick = None
        if 'first_actor_detection' not in physical:
            label = 'MISSING_DETECTION_FIELD'
        elif physical['first_actor_detection'] is None:
            label = 'EXPLICIT_NONE_IN_ACTUAL_PREFIX'
        else:
            tick = physical['first_actor_detection']['native_tick']
            assert type(tick) is int and tick >= 0, 'DETECTION_TICK'
            if normal is None:
                label = 'DETECTED_NORMAL_BOUND_UNKNOWN'
            else:
                assert type(normal) is int and normal >= 0, 'NORMAL_BOUND'
                label = 'DURING_NORMAL' if tick <= normal else 'AFTER_NORMAL'
        rows.append(dict(canonical_row_index=i, method=item['method'], task_id=item['task_id'],
            classification=item['classification'], detection_status=label,
            first_detection_native=tick, saved_normal_native=normal))
        grouped[(item['method'], item['classification'])][label] += 1
        all_counts[label] += 1
        class_counts[item['classification']] += 1
        if item['method'] != 'RP-CCR' and item['classification'] == 'valid_refusal':
            clean_comparator_counts[label] += 1
    assert class_counts == dict(whole=7, valid_refusal=53, technical=12), 'CLASS_COUNTS'
    assert sum(clean_comparator_counts.values()) == 51, 'CLEAN_COMPARATOR51'
    return dict(passed=True, scope='CANONICAL_SAVED_ACTOR_DETECTION_FIELDS_NOT_DYNAMIC_AVOIDANCE_OR_CAUSAL_EFFECT',
        created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        input_sha256=pins, input_bytes=total, rows=rows,
        method_classification_counts=[dict(method=k[0], classification=k[1], counts=dict(v))
                                      for k, v in grouped.items()],
        all72_detection_counts=dict(all_counts), original_class_counts=dict(class_counts),
        clean51_comparator_detection_counts=dict(clean_comparator_counts),
        unexecuted_original_slots=48,
        missing_fields_not_no_detection=True,
        conditioning_on_actual_exposure_not_a_matched_causal_comparison=True,
        same_information_availability_not_same_trajectory_sensor_values=True,
        dynamic_avoidance_ability_or_superiority_or_mechanism_gain_inferred=False,
        old_controller_Source_model_arrays_geometry_physics_replay_audit_calls=0,
        original120_mechanism20_new8_unchanged=True,
        provenance='LOCAL_AFTER_V2212_SELECTED_REPORTING_ARCHIVE_NOT_IN_THAT_RELEASE')


if __name__ == '__main__':
    assert not OUT.exists(), 'READOUT_ALREADY_EXISTS'
    try:
        result = execute()
    except Exception as error:
        result = dict(passed=False, first_error=repr(error), retry_allowed=False)
    raw = json.dumps(result, separators=(',', ':'), allow_nan=False).encode()+b'\n'
    assert len(raw) <= 49152, 'OUTPUT_CAP'
    with OUT.open('xb') as stream:
        stream.write(raw)
    print(json.dumps(dict(passed=result['passed'], bytes=len(raw))))
    if not result['passed']:
        raise SystemExit(1)
