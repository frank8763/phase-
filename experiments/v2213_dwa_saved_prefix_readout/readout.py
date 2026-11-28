"""Only saved scalars and canonical review; no arrays or old functions."""
import datetime
import hashlib
import json
import math
import os
from pathlib import Path

R = Path(__file__).resolve().parents[2]
P = R / 'runs/v2152_weekend_research_program/DWA_SAVED_PREFIX_READOUT.json'
A = R / 'runs/v1806_dwa_common_phase/actual'
REVIEW = R / 'runs/v1806_dwa_common_phase/RUNTIME_CLOSED_REVIEW.json'


def execute():
    assert os.sched_getaffinity(0) == {0}, 'CPU0_REQUIRED'
    pins = {}
    total = 0

    def read(p):
        nonlocal total
        raw = p.read_bytes()
        total += len(raw)
        assert len(raw) <= 2097152 and total <= 2097152, 'READ_CAP'
        pins[str(p.relative_to(R))] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    review = read(REVIEW)
    assert pins[str(REVIEW.relative_to(R))] == 'c32e8633af66961c3818583e5861975e2a6194b78270756ba5a90d19b2480cc9', 'CANONICAL_REVIEW_SHA'
    rows = []
    for i in range(9):
        q = read(A / f'cycle_{i:04d}_query.json')
        s = read(A / f'cycle_{i:04d}_shadow.json')
        origin = s['origin_packet']
        assert q['origin_native'] == origin['native_tick'] == i * 10, 'ORIGIN_ORDER'
        assert q['receipt']['packet_sha256'] == s['origin_packet_sha256'], 'PAIRED_ORIGIN'
        assert q['query_returned'] is True, 'QUERY_RETURN_NOT_SAVED'
        failed = sorted(k for k, v in s['checks'].items() if v is False)
        assert all(type(v) is bool for v in s['checks'].values()), 'CHECK_TYPES'
        floor = s['required_raw_m']
        assert math.isfinite(floor), 'FINITE_FLOOR'
        rows.append(dict(cycle=i, origin_native=origin['native_tick'],
            command=q['command'], measured_body=origin['body'],
            actor_discovered=origin['dynamic_discovered'], causal_source_present=s['causal_source'] is not None,
            shadow_passed=s['passed'], failed_checks=failed,
            predicted_minimum_raw_m=s['minimum_raw_m'],
            terminal_full_cycle_raw_m=s['terminal_full_cycle_raw_m'],
            required_raw_m=floor, margin_m=s['minimum_raw_m']-floor,
            terminal_margin_m=s['terminal_full_cycle_raw_m']-floor))
    first, last = rows[0], rows[-1]
    audit = review['independent_audit']
    assert audit['normal_native_with_current_admission'] == 80, 'CANONICAL_NORMAL_COUNT'
    assert review['actual_native'] == review['own_replay_native'] == 280, 'CANONICAL_PREFIX_COUNTS'
    assert [r['shadow_passed'] for r in rows] == [True]*8+[False], 'SAVED_PASS_CHRONOLOGY'
    return dict(passed=True, scope='SAVED_DWA_COMMON01_SCALAR_CHRONOLOGY_ONLY',
        created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        input_sha256=pins, input_bytes=total, rows=rows,
        initial_to_last_query_origin_displacement_m=math.dist(first['measured_body'][:2],last['measured_body'][:2]),
        initial_to_last_saved_margin_change_m=last['margin_m']-first['margin_m'],
        canonical_normal_native=80, canonical_errorstop_native=200,
        canonical_actual_native=280, canonical_replay_native=280,
        canonical_actual_bad_contacts=review['physical']['bad_contacts'],
        canonical_actual_minimum_clearance_m=review['physical']['minimum_actual_clearance_m'],
        canonical_replay_max_error=review['replay']['maximum_qpos_qvel_ctrl_mocap_error'],
        canonical_whole_passed=review['qualified_whole_navigation_passed'],
        first_violation_tick_and_normal_vs_stop_tail_location_not_identified=True,
        causal_failure_explanation_or_all_DWA_tasks_generalization=False,
        original_controller_geometry_Source_models_plant_replay_new_audit_calls=0,
        original120_mechanism20_new8_unchanged=True,
        provenance='LOCAL_AFTER_V2212_SELECTED_REPORTING_ARCHIVE_NOT_IN_THAT_RELEASE')


if __name__ == '__main__':
    assert not P.exists(), 'ALREADY_READ_OUT'
    try:
        value = execute()
    except Exception as error:
        value = dict(passed=False, first_error=repr(error), retry_allowed=False)
    raw = json.dumps(value, separators=(',', ':'), allow_nan=False).encode()+b'\n'
    assert len(raw) <= 8192, 'OUTPUT_CAP'
    with P.open('xb') as stream:
        stream.write(raw)
    print(json.dumps(dict(passed=value['passed'], bytes=len(raw))))
    if not value['passed']:
        raise SystemExit(1)
