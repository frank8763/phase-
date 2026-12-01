"""Rebuild the native-15 PRIEST boundary from the closed common_05 records."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys


REPO = Path(__file__).resolve().parents[2]
PRIOR = REPO/'runs/manual_dec01_priest_low_speed_dependency_production'
OUT = PRIOR/'assignments/PRIEST/common_05/actual'


def read(path):
    return json.loads(path.read_bytes())


def file_sha(path):
    return sha256(path.read_bytes()).hexdigest()


def measured_body(np, position, velocity):
    r, i, j, k = position[3:7]
    yaw = np.arctan2(2*(r*k+i*j), 1-2*(j*j+k*k))
    forward = velocity[0]*np.cos(yaw)+velocity[1]*np.sin(yaw)
    return [float(position[0]), float(position[1]), float(yaw), float(forward), float(velocity[5])]


def prepare(root):
    import numpy as np
    from experiments.manual_dec01_remaining import priest_online
    from experiments.manual_dec01_remaining.priest_formal_audit import verify_reply
    from experiments.manual_dec01_remaining.priest_transport import selected_port
    from experiments.manual_four_lane.assembly import shared_frame
    from experiments.manual_four_lane.priest_projection import SIGNED_ORIGIN_AUTHORIZATION
    from experiments.manual_four_lane.publish_initializer_inputs import enc, save
    from experiments.manual_four_lane.record_block_reader import Reader as PhysicalReader
    from experiments.manual_four_lane.source_snapshot import load_snapshot
    from experiments.manual_four_lane_batch.batch_records import Reader
    from experiments.manual_four_lane_batch.compact_paths import CompactPaths
    from experiments.manual_four_lane_batch.priest_current import build
    from experiments.v1288_baseline_interface.contract import twist

    completion = read(OUT.parent/'COMPLETION.json')
    proof = read(PRIOR/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json')
    original = read(PRIOR/'AFTERNOON_FORMAL_RESULT.json')
    assert completion['closed'] and completion['result_sha256'] == file_sha(OUT/'RESULT.json')
    assert proof['release_id'] == 464351429 and proof['all_actual_Git_block_member_whole_index_SHA']
    assert original['classification'] == 'TECHNICAL_CENSOR'
    result = read(OUT/'RESULT.json')
    assert result['first_error']['error'] == "ValueError('PRIEST_CURRENT_ORIGIN_DOMAIN')"
    assert result['secondary_errors'][0]['error'] == "KeyError('NLP_returns')"
    physical = PhysicalReader(OUT/'PHYSICAL_RECORDS.blocks', result['physical']['packed_physical'])
    states = physical.arrays(np, full=True)
    journal = read(OUT/'APPLIED_JOURNAL.json')
    assert all(0. < row['request'][0] < .005 for row in journal[:15])
    assert not np.any(states['ctrl'][1:16, :4])
    body = [measured_body(np, row, velocity)
            for row, velocity in zip(states['qpos'][:16], states['qvel'][:16], strict=True)]
    first_negative = next(i for i, sample in enumerate(body) if sample[3] < 0.)
    assert first_negative == 13

    receipt = result['batch_records']
    pack = OUT/'BATCH_RECORDS.bin'
    assert pack.stat().st_size == receipt['bytes'] and file_sha(pack) == receipt['file_sha256']
    old_source = load_snapshot(PRIOR/'FROZEN_SOURCE_INPUTS.json.gz')['files']
    source = dict(old_source, **{SIGNED_ORIGIN_AUTHORIZATION: file_sha(root/'AUTHORIZATION.json')})
    sys.path[:0] = [str(REPO/'experiments/manual_four_lane'),
                    str(REPO/'experiments/v2271_joined_initializer_recording_driver')]
    import context

    with pack.open('rb') as stream:
        reader = Reader(stream, byte_cap=receipt['bytes'])
        assert reader.chain.hex() == receipt['chain_sha256']
        records = CompactPaths(OUT, reader, numpy=np, fallback_json=read,
                               fallback_npz=np.load, fallback_sha=file_sha)
        current = records.read_json(OUT/'cycle_000015_origin.json')['receipt']
        selected = records.read_json(OUT/'FILTER_QUERY_0003_ROUTE.json')['selected']
        sensor = records.read_json(OUT/'SCCR_UNION_000015.json')
        assert current['packet']['body'] == body[15]
        assert selected['gear'] == 1 and current['packet']['dynamic_discovered'] is False
        nlp_returns = 0
        for i in range(3):
            message = records.read_json(OUT/f'FILTER_QUERY_{i:04d}_INPUT.json')
            wrap = records.read_json(OUT/f'FILTER_QUERY_{i:04d}_RESULT.json')
            expected = records.read_json(OUT/f'FILTER_QUERY_{i:04d}_PROPOSAL.json')
            assert wrap['transport_ack'] == priest_online.frame_ack(message)
            assert verify_reply(np, message, wrap, source=old_source) == expected
            nlp_returns += wrap['answer']['evidence']['PROJECTION_RAW_RETURN.json']['calls']
    closed = read(OUT/'FILTER_NATIVE_CLOSED.json')
    assert closed['optimizer_calls'] == closed['projection_calls'] == nlp_returns == 3
    assert 'NLP_returns' not in closed
    task = read(OUT.parent/'PILOT_TASK.json')
    fresh = context.load('PRIEST_native15_regression_exact_request',context.C/'current_request.py').build(
        np, current, None, selected, source, run_id=task['run_id'])
    frame = shared_frame(fresh, current, sensor, np, source)
    port = selected_port(source)
    try:
        build(frame, selected, port, old_source)
    except ValueError as failure:
        assert str(failure) == 'PRIEST_CURRENT_ORIGIN_DOMAIN'
    else:
        raise AssertionError('OLD_INPUT_ACCEPTED_RETAINED_NEGATIVE_SPEED')
    rebuilt = priest_online.request(frame, selected, port, source, sequence=0)
    origin = rebuilt['bundle']['current']
    assert origin['signed_initial_speed_m_s'] == body[15][3]
    assert rebuilt['bundle']['projection']['body'] == body[15]
    assert rebuilt['bundle']['author']['initial_state'][2:4] == origin['rear_velocity_world']
    immutable = deepcopy(frame)
    assert immutable['current']['shared_information']['measured_packet'] == current['packet']
    wire = json.dumps(rebuilt, allow_nan=False).encode()+b'\n'
    assert sha256(wire).hexdigest() == priest_online.frame_ack(rebuilt)['sha256']
    adapter = REPO/'experiments/v958_hold_steering_contract/vehicle_control.py'
    assert b'abs(float(np.clip(v,-.15,.30)))<.005' in adapter.read_bytes()
    save(root/'RETAINED_ORIGIN_WIRE.json',wire)
    report = dict(passed=True, old_formal_release=proof['release_id'], native=15,
        original_result_sha256=file_sha(OUT/'RESULT.json'), original_physical_sha256=file_sha(OUT/'PHYSICAL_RECORDS.blocks'),
        original_batch_sha256=file_sha(pack), original_close_sha256=file_sha(OUT/'FILTER_NATIVE_CLOSED.json'),
        signed_body_speed_m_s=body[15][3], first_negative_native=first_negative,
        speed_prefix_m_s=[row[3] for row in body], qvel_world_xy=states['qvel'][15,:2].tolist(),
        braking_deadband_m_s=.005, command_speeds_m_s=[row['request'][0] for row in journal[:15]],
        maximum_original_actuator_command=float(np.max(np.abs(states['ctrl'][1:16,:4]))),
        adapter_source_sha256=file_sha(adapter), original_NLP_returns_recounted=nlp_returns,
        saved_forward_displacement_m=float((states['qpos'][15,:2]-states['qpos'][0,:2])
             @np.array([np.cos(body[15][2]),np.sin(body[15][2])])),
        retained_wire_sha256=sha256(wire).hexdigest(), new_CEM_calls=0, new_vehicle_steps=0)
    save(root/'RETAINED_ORIGIN_DIAGNOSIS.json',enc(report))
    return report
