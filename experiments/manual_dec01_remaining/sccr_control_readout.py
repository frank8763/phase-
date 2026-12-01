"""Feed the new qualification's real 186-value frame to the SCCR controller."""

from hashlib import sha256
import json
import os
from pathlib import Path

from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.manual_four_lane_batch.batch_records import Reader
from experiments.v1288_baseline_interface.contract import twist
from experiments.v2175_sccr_persistent_controller.controller import Controller


REPO = Path(__file__).resolve().parents[2]
ROOT = REPO/'runs/manual_dec01_sccr_frame_quota_qualification'


def read(path):
    return json.loads(path.read_bytes())


def run():
    if os.sched_getaffinity(0) != {2}:
        raise ValueError('SCCR_READOUT_CPU2_REQUIRED')
    owner = ROOT/'qualification/SCCR'
    output = owner/'actual'
    task = read(owner/'PILOT_TASK.json')
    completion = read(owner/'COMPLETION.json')
    result_raw = (output/'RESULT.json').read_bytes()
    result = json.loads(result_raw)
    assert completion['passed'] and completion['result_sha256'] == sha256(result_raw).hexdigest()
    assert result['recording_qualification_passed'] and result['navigation']['normal_native'] == 0
    controller_sources = ('experiments/v2175_sccr_persistent_controller/controller.py',
                          'experiments/v2173_sccr_inner_control_readout/readout.py',
                          'experiments/v2171_sccr_control_contract_readout/study.py',
                          'experiments/v2170_sccr_live_source_scope/assemble.py',
                          'experiments/v2174_shared_virtual_command_domain/domain.py')
    frozen = load_snapshot(ROOT/'FROZEN_SOURCE_INPUTS.json.gz')['files']
    for name in controller_sources:
        assert sha256((REPO/name).read_bytes()).hexdigest() == frozen[name]
    receipt = result['batch_records']
    path = output/'BATCH_RECORDS.bin'
    assert sha256(path.read_bytes()).hexdigest() == receipt['file_sha256']
    with path.open('rb') as stream:
        reader = Reader(stream, byte_cap=receipt['bytes'])
        assert reader.chain.hex() == receipt['chain_sha256']
        packet = reader.read('SCCR_UNION_000000.json')
        record = json.loads(packet)
    frame = read(output/'UNIFIED_LIVE_INPUT_QUALIFICATION.json')
    assert frame['independent_sensor_bytes']['complete186_arithmetic_byte_exact']
    assert len(record['observation186']) == 186
    episode = task['run_id']
    controller = Controller(episode)
    try:
        proposal = controller.propose(record, episode_id=episode)
        request = proposal['request']
        assert request[2] is False and proposal['physical_authority'] is False
        speed, yaw_rate = twist(*request[:2])
        assert proposal['origin_native'] == 0 and controller.commits == 0
        try:
            controller.propose(record, episode_id=episode)
        except ValueError as error:
            assert str(error) == 'PENDING_PROPOSAL_NOT_COMMITTED'
        else:
            raise AssertionError('SCCR allowed another proposal without a recorded application')
    finally:
        controller.close()
    return dict(scope='SCCR_SAVED_ACTUAL_FRAME_CONTROLLER_READOUT', assigned_cpu=2,
                original_source_members=controller_sources, frame_sha256=sha256(packet).hexdigest(),
                frame_native=0, observations=186, proposal=proposal, speed_m_s=speed,
                yaw_rate_rad_s=yaw_rate, original_command_domain_verified=True,
                duplicate_without_commit_refused=True, new_actor_forwards=0,
                new_vehicle_native=0, controller_commits=0, formal_started=False)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))
