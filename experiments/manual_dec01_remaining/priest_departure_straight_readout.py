"""Reproduce actual first-steer evidence and verify the terminal-origin receipt."""

import json
import os
from pathlib import Path
import sys

import numpy as np

from experiments.manual_dec01_remaining import priest_departure
from experiments.manual_dec01_remaining.afternoon_peer import read, sha
from experiments.manual_dec01_remaining.priest_departure_readout import adapter_outputs
from experiments.manual_dec01_remaining.priest_formal_audit import verify_origin_refusal
from experiments.manual_dec01_remaining.priest_provider import Priest
from experiments.manual_four_lane.priest_projection import KMAX
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.manual_four_lane_batch.batch_records import Reader
from experiments.manual_four_lane_batch.compact_paths import CompactPaths


R = Path(__file__).resolve().parents[2]
PRIOR = R/'runs/manual_dec01_priest_departure_profile_production'


def run(root):
    if os.sched_getaffinity(0) != {5}:
        raise ValueError('PRIEST_SAVED_TERMINAL_READOUT_CPU5')
    result_owner = PRIOR/'departure_qualification/PRIEST/common_01'
    out = result_owner/'actual'
    grant = root/'AUTHORIZATION.json'
    source = load_snapshot(PRIOR/'FROZEN_SOURCE_INPUTS.json.gz')['files']
    source = dict(source, **{priest_departure.STRAIGHT_AUTHORIZATION:sha(grant)})
    proof = read(PRIOR/'DEPARTURE_REMOTE_CLOSURE.json')
    completion = read(result_owner/'COMPLETION.json')
    result = read(out/'RESULT.json')
    setup = read(out/'physics/SETUP.json')
    assert proof['all_actual_Git_block_member_whole_index_SHA'] is True and proof['release_id']==464496254
    assert completion['result_sha256']==sha(out/'RESULT.json') and result['own_replay_native']==215
    assert result['new_actual_native']==215 and result['replay']['maximum_qpos_qvel_ctrl_mocap_error']==0
    p=out/'BATCH_RECORDS.bin'
    assert sha(p)==result['batch_records']['file_sha256']
    sys.path[:0]=[str(R/'experiments/manual_four_lane'),str(R/'experiments/v2271_joined_initializer_recording_driver')]
    import context

    with p.open('rb') as stream:
        access=CompactPaths(out,Reader(stream,byte_cap=p.stat().st_size),numpy=np,
                            fallback_json=read,fallback_npz=np.load,fallback_sha=sha)

        def saved(name):
            return access.read_json(out/name)

        last=saved('FILTER_QUERY_0002_PROPOSAL.json')['raw_request']
        start=saved('cycle_000000_origin.json')['receipt']['packet']['body']
        receipt=saved('cycle_000015_origin.json')['receipt']
        earlier=saved('cycle_000010_origin.json')['receipt']['packet']
        selected=saved('FILTER_QUERY_0003_ROUTE.json')['selected']
        gear=selected['gear']
        b=receipt['packet']['body']
        excess=abs(b[4])-abs(b[3])*KMAX
        assert gear==1 and 0<=b[3]<=.1 and excess>0.01
        new=priest_departure.straight_departure(last,10)
        _, ctrl=adapter_outputs(new,earlier,setup)
        assert ctrl[:2]==[0.,0.] and min(ctrl[2:])>0.
        assert priest_departure.straight_departure(last,60) is last

        writes={}
        builder=context.load('priest_saved_terminal_exact_request',context.C/'current_request.py').build
        task=read(result_owner/'PILOT_TASK.json')
        port=saved('FILTER_QUERY_0002_INPUT.json')['bundle']['author']['port_identity']

        def no_peer(*_):
            raise AssertionError('PRE_DISPATCH_REFUSAL_CONTACTED_PEER')

        provider=Priest(task=task,source=source,np=np,save=writes.__setitem__,
                       build_request=builder,client_factory=no_peer,port=port)
        provider.bind_shared_sensor(lambda r:saved('SCCR_UNION_000015.json'))
        provider.queries=3
        try:
            provider.propose(receipt,selected,causal=None,query=3)
        except ValueError as error:
            assert str(error)=='PRIEST_CURRENT_ORIGIN_DOMAIN'
        else:
            raise AssertionError('SAVED_CURVATURE_VIOLATION_ACCEPTED')
        name='FILTER_QUERY_0003_ORIGIN_REFUSAL.json'
        assert set(writes)=={name} and provider.queries==3 and provider.client is None
        retained=writes[name]
        verify_origin_refusal(retained,retained['frame'],selected,port,source,3)
        try:
            verify_origin_refusal(dict(retained,sent_to_peer=True),retained['frame'],selected,port,source,3)
        except ValueError as error:
            assert str(error)=='PRIEST_AUDIT_ORIGIN_REFUSAL_BOUNDARY'
        else:
            raise AssertionError('CHANGED_REFUSAL_TRANSPORT_ACCEPTED')
    return dict(prior_release=proof['release_id'],failure_native=15,body=b,body_yaw_threshold_excess_rad_s=excess,
        admissible_measured_yaw_magnitude_rad_s=abs(b[3])*KMAX,previous_twist=last,
        straight_twist_on_same_input=new,straight_adapter_actuator_outputs=ctrl,
        observed_forward_displacement_m=priest_departure.movement(start,b,gear)['forward_distance_m'],
        previous_exact_replay_native=215,
        terminal_actual_frame_rebuilt=True,terminal_tampered_transport_rejected=True,
        model_calls=0,optimizer_calls=0,vehicle_steps=0,physical_movement_qualification=False)
if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1]).absolute()),sort_keys=True))
