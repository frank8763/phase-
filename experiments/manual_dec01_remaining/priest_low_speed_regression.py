"""Reproject the real common_04 second-frame author return through V2 once."""

from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time


REPO = Path(__file__).resolve().parents[2]
PRIOR = REPO/'runs/manual_dec01_priest_stream_production'
ROOT = REPO/'runs/manual_dec01_priest_low_speed_dependency_production'
ACTUAL = PRIOR/'assignments/PRIEST/common_04/actual'
OUTPUT = ROOT/'low_speed_regression/actual'
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def second_frame(np):
    from experiments.manual_four_lane_batch.batch_records import Reader
    from experiments.manual_four_lane_batch.compact_paths import CompactPaths

    previous = read(PRIOR/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json')
    summary = read(PRIOR/'AFTERNOON_FORMAL_RESULT.json')
    closed = read(ACTUAL.parent/'COMPLETION.json')
    assert previous['release_id'] == 464317342 and previous['all_actual_Git_block_member_whole_index_SHA']
    assert summary['classification'] == 'TECHNICAL_CENSOR' and closed['closed']
    assert closed['result_sha256'] == digest(ACTUAL/'RESULT.json')
    receipt = read(ACTUAL/'RESULT.json')['batch_records']
    path = ACTUAL/'BATCH_RECORDS.bin'
    assert path.stat().st_size == receipt['bytes'] and digest(path) == receipt['file_sha256']
    with path.open('rb') as stream:
        reader = Reader(stream, byte_cap=receipt['bytes'])
        assert reader.chain.hex() == receipt['chain_sha256']
        records = CompactPaths(ACTUAL, reader, numpy=np, fallback_json=read,
                               fallback_npz=np.load, fallback_sha=digest)
        message, wire, reply = (records.read_json(ACTUAL/f'FILTER_QUERY_0001_{label}.json')
                                for label in ('INPUT', 'WIRE', 'RESULT'))
    ack = reply['transport_ack']
    assert ack['sequence'] == 1 and sha256(wire['text'].encode()).hexdigest() == ack['sha256']
    assert json.loads(wire['text']) == message and message['frame']['current']['native'] == 5
    return message, reply


def run():
    from experiments.manual_four_lane.native_affinity import install as seal
    from experiments.v2333_manual_four_cpu.resource_policy import install, report
    from experiments.v2334_four_lane_io.entry_support import receive, verify

    install('PRIEST')
    seal()
    locks, identity = receive('PRIEST')
    try:
        from experiments.manual_dec01_remaining.priest_worker import NoVehicleImports
        from experiments.manual_four_lane.priest_author_qualification import DEPS, check_dependencies, load

        check_dependencies()
        sys.path.insert(0, str(DEPS/'site'))
        sys.meta_path.insert(0, NoVehicleImports())
        import numpy as np
        from scipy.optimize import minimize
        from experiments.manual_dec01_remaining import priest_online
        from experiments.manual_dec01_remaining.priest_formal_audit import verify_reply
        from experiments.manual_dec01_remaining.priest_transport import projection_input_receipt
        from experiments.manual_four_lane import priest_projection as projector
        from experiments.manual_four_lane.publish_initializer_inputs import enc, save
        from experiments.manual_four_lane.source_snapshot import load_snapshot
        from experiments.v1288_baseline_interface.contract import twist
        from experiments.v2176_sccr_common_plant_component import geometry
        from experiments.v2177_priest_vector_orientation.collocation import arc

        index = ROOT/'FROZEN_SOURCE_INPUTS.json.gz'
        core = read(ROOT/'SOURCE_FREEZE.json')
        source = load_snapshot(index)['files']
        recovery = read(ROOT/'ACTUAL_INPUT_RECOVERY.json')
        attempt = read(OUTPUT.parent/'ONCE.json')
        assert identity['boot_id'] == attempt['boot_id'] and identity['actual_cpu'] == [3]
        assert digest(index) == core['snapshot_sha256'] == recovery['snapshot_sha256'] == attempt['snapshot_sha256']
        assert recovery['every_actual_remote_block_member_whole_index_SHA']
        assert attempt['maximum_projection_calls'] == 1 and attempt['vehicle_steps_allowed'] == 0
        assert priest_online.projection_identity(source) == projector.LOW_SPEED_IDENTITY
        assert all(digest(REPO/name) == expected for name, expected in source.items())

        message, old = second_frame(np)
        ack = priest_online.frame_ack(message)
        assert ack == old['transport_ack']
        old_answer = old['answer']
        old_evidence = old_answer['evidence']
        retained = old_evidence['AUTHOR_RETURN.json']
        author = retained['candidate']['reply']
        request = message['bundle']['projection']
        old_command = old_answer['reply']['projection']['proposal']['raw_request']
        try:
            twist(*old_command[:2])
        except ValueError as failure:
            assert str(failure) == 'ROTATION_WITHOUT_DRIVE'
        else:
            raise AssertionError('THE_RETAINED_FRAME_MUST_EXPOSE_THE_OLD_FAILURE')

        problem = projector.Problem(np, request, author, arc, geometry, low_speed_gate=True)
        old_vector = np.frombuffer(bytes.fromhex(old_evidence['PROJECTION_RAW_RETURN.json']['x_bytes_hex']), dtype='<f8')
        old_constraint = float(problem.evaluate(old_vector)['inequalities'][-1])
        assert problem.first_speed_limit[0] == -1 and old_constraint < -1e-8
        evidence = {'AUTHOR_RETURN.json': retained}

        def record(name, value):
            assert name not in evidence
            evidence[name] = projection_input_receipt(value) if name == 'PROJECTION_INPUT.json' else value

        authority = dict(scope='FRESH_AUTHOR_PRIEST_ORIENTATION_POSTPROJECTION_ONLY',
                         models_authorized=False, actual_remote_source_verified=True,
                         maximum_projection_calls=1, input_sha256=projector.digest(request),
                         implementation_sha256=source[str(Path(projector.__file__).relative_to(REPO))],
                         deadline_unix=attempt['deadline_unix'])
        verify(locks)
        projection = projector.project(request, author, np=np, minimize=minimize, load=load,
                                       admission=lambda: authority, record=record, low_speed_gate=True)
        wrapper = dict(passed=True, transport_ack=ack,
                       answer=dict(reply=priest_online.reply(message, projection, ack=ack),
                                   evidence=evidence, stages=old_answer['stages']))
        proposal = verify_reply(np, message, wrapper, source=source)
        assert proposal is not None
        command = proposal['raw_request']
        twist(*command[:2])
        assert abs(command[0]) < projector.MIN_ROTATING_SPEED and abs(command[1]) <= projector.MAX_LOW_SPEED_YAW
        assert projection['minimum_sampled_clearance'] >= geometry.REQUIRED
        assert projection['maximum_equality_residual'] <= 1e-8
        assert time.time() < attempt['deadline_unix']
        verify(locks)
        save(OUTPUT/'REPROJECTED_REPLY.json', enc(wrapper))
        result = dict(passed=True, snapshot_sha256=core['snapshot_sha256'],
                      old_formal_release_id=464317342, old_frame_ack=ack, old_command=old_command,
                      old_common_command_rejection='ROTATION_WITHOUT_DRIVE', old_new_constraint=old_constraint,
                      new_command=command, measured_curvature=float(problem.initial_full[problem.ks]),
                      minimum_sampled_clearance_m=projection['minimum_sampled_clearance'],
                      required_sampled_clearance_m=geometry.REQUIRED,
                      maximum_equality_residual=projection['maximum_equality_residual'],
                      projected_reply_sha256=digest(OUTPUT/'REPROJECTED_REPLY.json'),
                      independent_reply_audit=True, projection_calls=1,
                      new_author_cem_calls=0, vehicle_steps=0, resources=report())
        save(OUTPUT/'RESULT.json', enc(result))
        print(json.dumps(result, sort_keys=True), flush=True)
    finally:
        for fd in locks:
            os.close(fd)


if __name__ == '__main__':
    run()
