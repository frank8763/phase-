"""Exercise the new seams using the retained native records, without a plant."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import numpy as np

from experiments.manual_dec01_remaining import priest_online
from experiments.manual_four_lane.channel import FrameChannel
from experiments.manual_four_lane.method_artifacts import verify_shared_frame
from experiments.manual_four_lane.priest_projection import Problem, digest, first_control
from experiments.manual_four_lane.record_block_access import RecordAccess
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.manual_four_lane_batch.batch_records import Reader
from experiments.manual_four_lane_batch.compact_paths import CompactPaths
from experiments.manual_four_lane_batch.wire_records import DepthWireRecords
from experiments.v2176_sccr_common_plant_component import geometry
from experiments.v2177_priest_vector_orientation.collocation import arc


ROOT = Path(__file__).resolve().parents[2]
EARLIER = ROOT/'runs/manual_dec01_sensor_owner'
FORMAL = ROOT/'runs/manual_dec01_morning_approval_filters'


def read(path):
    return json.loads(path.read_bytes())


def file_sha(path):
    return sha256(path.read_bytes()).hexdigest()


def checked_reader(stream, expected):
    reader = Reader(stream, byte_cap=expected['bytes'])
    assert reader.chain.hex() == expected['chain_sha256']
    assert len(reader.index) == expected['members']
    return reader


def sccr():
    sys.path.insert(0, str(ROOT/'experiments/manual_four_lane'))
    os.environ['PHASE_FILTER_METHOD'] = 'SCCR'
    os.environ['PHASE_UNIFIED_PSF_ROOT'] = 'batch-sensor-owner'
    import context

    source = load_snapshot(EARLIER/'FROZEN_SOURCE_INPUTS.json.gz')['files']
    owner = EARLIER/'qualification/SCCR'
    out = owner/'actual'
    result = read(out/'RESULT.json')
    assert file_sha(out/'RESULT.json') == read(owner/'COMPLETION.json')['result_sha256']
    assert 'unexpected keyword argument' in result['first_error']['error']
    task = read(owner/'PILOT_TASK.json')
    receipt = result['batch_records']
    path = out/'BATCH_RECORDS.bin'
    assert not list(out.glob('SCCR_UNION_[0-9]*.json'))
    assert file_sha(path) == receipt['file_sha256']

    class SavedSourcePins:
        def pinned(self, path):
            assert source[str(path.relative_to(ROOT))] == file_sha(path)

    context.ACTIVE_EXEC_GUARD = SavedSourcePins()
    context.CAPTURE_LAYOUT = 'PHREC1_BATCH'
    try:
        with path.open('rb') as stream:
            records = DepthWireRecords(out, checked_reader(stream, receipt), numpy=np,
                fallback_json=read, fallback_npz=np.load, fallback_sha=file_sha)
            context.BATCH_ACCESS = records
            physical = RecordAccess(out, out/'PHYSICAL_RECORDS.blocks',
                                    result['physical']['packed_physical'], np, real_json=read)
            physical_np = physical.namespace({})['np']
            base = ROOT/'experiments/v2176_sccr_common_plant_component'
            union = context.load('dec01_saved_audit_derived', base/'union_audit.py')
            frames = union.audit_saved(physical_np, out, task, source)
            assert len(frames) == 1 and frames[0]['complete186_arithmetic_byte_exact']
            args = saved_origin(context, base, physical, records)
            assert union.verify_record(*args, frame_index=0) == union.verify_record(*args)
            for wrong in (False, True, -1, 1):
                try:
                    union.verify_record(*args, frame_index=wrong)
                except ValueError as error:
                    assert str(error) == 'SCCR_FRAME_ORDINAL_OR_NATIVE_CADENCE'
                else:
                    raise AssertionError('SCCR accepted a bad frame ordinal')
    finally:
        context.BATCH_ACCESS = context.ACTIVE_EXEC_GUARD = None
    return dict(actual_saved_frames=len(frames), frames=frames, original_failure_retained=True,
                actual_qualification_repeated=False, new_physical_steps=0)


def saved_origin(context, base, physical, records):
    out = records.output
    task = read(out.parent/'PILOT_TASK.json')
    record = records.read_json(out/'SCCR_UNION_000000.json')
    previous = context.load('dec01_sccr_audit_controller', base/'cp_controller.py').Controller(task['run_id'])
    try:
        arrays = physical.index.arrays(np, full=True)
        return (np, task, 0, record, records.read_json(out/'SCCR_UNION_PRIVATE_000000.json'),
                records.read_json(out/'cycle_000000_origin.json')['receipt'],
                records.read_json(out/'SCCR_DEPTH_000000.json')['packet'], read(out/'physics/SETUP.json'),
                arrays['mocap_pos'][0], arrays['mocap_quat'][0], read(out/'SCCR_UNION_PUBLIC_ROUTE.json'),
                0, previous.previous_action())
    finally:
        previous.close()


def retag_frame(frame):
    source_frame = deepcopy(frame)
    current, request = source_frame['current'], source_frame['request']
    for record, key in ((current, 'input_sha256'), (request, 'request_sha256')):
        record.pop(key)
        record['method'] = 'PRIEST'
        if record is request:
            record['input_sha256'] = current['input_sha256']
        record[key] = digest(record)
    return source_frame


def priest():
    frozen = read(EARLIER/'PRIEST_SOURCE.json')
    recorded = EARLIER/'qualification/PRIEST/actual'
    files = frozen['files']
    frame = read(ROOT/frozen['frame'])
    selected = read(ROOT/frozen['route'])['selected']
    verify_shared_frame(frame, files)
    prior = read(recorded/'ACTUAL_REQUESTS.json')
    port = prior['author']['port_identity']
    message = priest_online.request(retag_frame(frame), selected, port, files, sequence=0)
    assert digest(prior) == frozen['request_bundle_sha256']
    author = read(recorded/'AUTHOR_RETURN.json')['candidate']['reply']
    saved = read(recorded/'PROJECTION_RAW_RETURN.json')
    outcome = read(recorded/'RESULT.json')['projected']
    assert saved['success'] and saved['status'] == 0 and outcome['passed']
    checked = Problem(np, prior['projection'], author, arc, geometry).evaluate(
        np.frombuffer(bytes.fromhex(saved['x_bytes_hex']), dtype=saved['x_dtype']))
    assert checked['minimum_clearance'] == outcome['minimum_sampled_clearance']
    assert float(abs(checked['equalities']).max()) <= 1e-8
    assert float(checked['inequalities'].min()) >= -1e-8
    assert first_control(checked['speeds'], checked['curvatures'], author['gear']) == outcome['proposal']['raw_request']
    projection = message['bundle']['projection']
    assert {k:v for k,v in projection.items() if k != 'author_input_sha256'} == {
        k:v for k,v in prior['projection'].items() if k != 'author_input_sha256'}

    channel = FrameChannel(maximum_frames=1)
    try:
        with channel.child.makefile('rb') as reader:
            ack = channel.send(message)
            assert json.loads(reader.readline()) == message
        answer = priest_online.reply(message, outcome, ack=ack)
        proposal = priest_online.proposal(message, answer)
        channel.acknowledge(ack)
        assert proposal['raw_request'] == outcome['proposal']['raw_request']
        bad = deepcopy(answer)
        bad['projection']['proposal']['origin_native'] += 5
        try:
            priest_online.proposal(message, bad)
        except ValueError:
            pass
        else:
            raise AssertionError('PRIEST accepted a foreign origin')
    finally:
        channel.close()

    source = load_snapshot(FORMAL/'FROZEN_SOURCE_INPUTS.json.gz')['files']
    causal = first_dynamic(source, port)
    return dict(saved_moving_native=message['frame']['current']['native'],
                saved_projection_command=proposal['raw_request'], actual_wire_ack=ack,
                saved_projection_constraints_rebuilt=True,
                actual_dynamic_saved_native=causal['frame']['current']['native'],
                causal_enclosure_radius_m=causal['bundle']['causal_swept_disk']['radius'],
                new_optimizer_calls=0, new_physical_steps=0)


def first_dynamic(source, port):
    out = FORMAL/'assignments/PSF/common_03/actual'
    receipt = read(out/'RESULT.json')['batch_records']
    with (out/'BATCH_RECORDS.bin').open('rb') as stream:
        records = CompactPaths(out, checked_reader(stream, receipt), numpy=np,
            fallback_json=read, fallback_npz=np.load, fallback_sha=file_sha)
        start = read(out/'RESULT.json')['physical']['first_actor_detection']['native_tick']//5
        for i in range(start, 1311):
            frame = records.read_json(out/f'FILTER_QUERY_{i:04d}_INPUT.json')
            if frame['current']['causal'] is None:
                continue
            selected = records.read_json(out/f'FILTER_QUERY_{i:04d}_ROUTE.json')['selected']
            message = priest_online.request(retag_frame(frame), selected, port, source, sequence=0)
            disk = message['bundle']['causal_swept_disk']
            assert message['bundle']['author']['dynamic_points_world'] == [disk['center']]
            assert disk['source_tick'] <= disk['source_scan_tick'] <= frame['current']['native']
            return message
    raise AssertionError('No retained causal frame found')


if __name__ == '__main__':
    print(json.dumps({'SCCR': sccr, 'PRIEST': priest}[sys.argv[1]](), sort_keys=True))
