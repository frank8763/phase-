"""Saved-data equations only; never import or execute historical helpers."""
import ast
import datetime
import hashlib
import json
import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARENT = ROOT / 'runs/v2152_weekend_research_program'
OUT = PARENT / 'SCCR_PROJECTION_SENSITIVITY.json'
PINNED = {
    'runs/v2173_sccr_inner_control_readout/RESULT.json': '2ef48ccc54ba125de93a20de84a2e58a164572c2a880585ba191ef029c71b16b',
    'runs/v2174_shared_virtual_command_domain/RESULT.json': 'fbb7544ca8410933e13e76448da0d5e088dd3f4a6a993ef34a3a7d102aa3ae01',
    'experiments/v2174_shared_virtual_command_domain/domain.py': '5f03d72dcb1f897f6904f4831e0df095d37a1cd407ee15f5ade2b5d194e594d6',
}


def readout():
    assert os.sched_getaffinity(0) == {0}
    raw = {}
    for name, digest in PINNED.items():
        raw[name] = (ROOT / name).read_bytes()
        assert len(raw[name]) < 1048576
        assert hashlib.sha256(raw[name]).hexdigest() == digest
    inner = json.loads(raw['runs/v2173_sccr_inner_control_readout/RESULT.json'])
    saved = json.loads(raw['runs/v2174_shared_virtual_command_domain/RESULT.json'])
    source = ast.parse(raw['experiments/v2174_shared_virtual_command_domain/domain.py'])
    definitions = {node.targets[0].id: node.value for node in source.body
                   if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    speed = ast.literal_eval(definitions['SPEED'])
    deadband = ast.literal_eval(definitions['DEADBAND'])
    curve_ast = definitions['CURVATURE']
    assert isinstance(curve_ast, ast.BinOp) and isinstance(curve_ast.op, ast.Div)
    curvature = ast.literal_eval(curve_ast.left) / ast.literal_eval(curve_ast.right)
    assert saved['inherited_raw_output_sha256'] == PINNED['runs/v2173_sccr_inner_control_readout/RESULT.json']
    assert saved['software_helper_sha256'] == PINNED['experiments/v2174_shared_virtual_command_domain/domain.py']
    assert [x['native'] for x in inner['saved_frames']] == [0, 5, 10]
    assert [x['native'] for x in saved['saved_inner_output_fixtures']] == [0, 5, 10]
    rows = []
    for original, projected in zip(inner['saved_frames'], saved['saved_inner_output_fixtures']):
        request, record = original['result'], projected['output']
        steer, wheel = request['virtual_steer_rad'], request['virtual_wheel_rad_s']
        params = request['source_default_effective_parameters']
        radius, base = params['wheel_radius'], params['wheel_base']
        assert record['raw_virtual'] == dict(virtual_steer_rad=steer,
            virtual_wheel_rad_s=wheel, wheel_radius_m=radius, wheelbase_m=base)
        raw_v, raw_k = radius * wheel, math.tan(steer) / base
        v = max(-speed, min(speed, raw_v))
        k = max(-curvature, min(curvature, raw_k))
        if abs(v) < deadband:
            v = 0.0
        residual = max(abs(v - record['request'][0]), abs(v * k - record['request'][1]),
                       abs(raw_v - record['raw_bicycle_velocity_m_s']),
                       abs(raw_k - record['raw_bicycle_curvature_m_inv']))
        assert residual <= 1e-15
        assert raw_v > speed > deadband and abs(raw_k) < curvature
        assert record['speed_saturated'] and not record['curvature_saturated']
        assert not record['deadband_applied']
        derivative = speed / (base * math.cos(steer) ** 2)
        rows.append(dict(native=original['native'], raw_wheel_rad_s=wheel,
            raw_v_m_s=raw_v, projected_twist=[v, v * k], equation_max_error=residual,
            wheel_speed_saturation_boundary_rad_s=speed / radius,
            saved_wheel_to_boundary_ratio=wheel / (speed / radius),
            wheel_positive_saturated_open_interval=[speed / radius, 'positive_infinity'],
            distance_to_wheel_boundary_rad_s=wheel - speed / radius,
            abs_steer_curvature_boundary_rad=math.atan(base * curvature),
            distance_to_steer_boundary_rad=math.atan(base * curvature) - abs(steer),
            Jacobian_input_steer_wheel_output_v_omega=[[0.0, 0.0], [derivative, 0.0]],
            Jacobian_rank=1, positive_steering_sensitivity_retained=True))
    return dict(passed=True, closed=True, scope='SAVED_REQUEST_CONDITIONAL_ADAPTER_SENSITIVITY_ONLY',
        created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        input_sha256=PINNED,
        diagnostic_code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        constants=dict(speed=speed, curvature=curvature, deadband=deadband),
        saved_rows=rows, rows_saturated=3, rows_total=3,
        policy_Jacobian_or_learned_vs_nominal_effect_measured=False,
        boundary_derivatives_and_unsaved_policy_regimes_not_inferred=True,
        V2176_clearance_refusal_causation_not_inferred=True,
        historical_controller_helper_actor_model_Source_physics_replay_audit_calls=0,
        old120_mechanism20_new8_unchanged=True,
        provenance='LOCAL_AFTER_d6dae_SEALED_V2185_NOT_OLD_RELEASE_COVERED')


if __name__ == '__main__':
    assert not OUT.exists()
    try:
        result = readout()
    except Exception as error:
        result = dict(passed=False, closed=True, first_error=repr(error),
                      retry_allowed=False, historical_execution_calls=0)
    payload = json.dumps(result, separators=(',', ':'), allow_nan=False).encode() + b'\n'
    assert len(payload) <= 8192
    with OUT.open('xb') as stream:
        stream.write(payload)
    print(json.dumps(dict(passed=result['passed'], bytes=len(payload))))
    if not result['passed']:
        raise SystemExit(1)
