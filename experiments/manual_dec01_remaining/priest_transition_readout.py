"""Rebuild the common_07 transition from exact saved state and optimizer bytes."""

import json
from math import atan, tan
from pathlib import Path

import numpy as np

from experiments.manual_dec01_remaining import priest_departure as departure
from experiments.manual_dec01_remaining.afternoon_peer import read, sha
from experiments.manual_dec01_remaining.priest_signed_origin_regression import measured_body
from experiments.manual_four_lane.priest_projection import KMAX, Problem, first_control
from experiments.manual_four_lane.record_block_reader import Reader as PhysicalReader
from experiments.manual_four_lane_batch.batch_records import Reader
from experiments.manual_four_lane_batch.compact_paths import CompactPaths
from experiments.v1288_baseline_interface.contract import twist
from experiments.v1035_signed_timed_input_source.signed_control import Adapter
from experiments.v805_static_five_continuation.actuator_commands import CommandMap
from experiments.v2176_sccr_common_plant_component import geometry
from experiments.v2177_priest_vector_orientation.collocation import arc


REPO = Path(__file__).resolve().parents[2]
PRIOR = REPO/'runs/manual_dec01_priest_departure_straight_production'


def center_angle(left, right):
    l, r = tan(left), tan(right)
    return atan(.30*(l/(.60+.27*l)+r/(.60-.27*r)))


def actuator_request(command, packet, setup):
    # On this saved moving branch the protected and parked wrappers delegate
    # to the signed allocator with virtual_rate=.6 and no speed episode.
    adapter = object.__new__(Adapter)
    adapter.commands = object.__new__(CommandMap)
    adapter.commands.lower, adapter.commands.upper = np.asarray(setup['limits']).T.copy()
    adapter.commands.rate = .08*np.asarray(setup['slew_per_second'])
    adapter.dt, adapter.virtual_rate = setup['dt'], .6
    adapter.last = np.asarray(packet['controller_memory']['last_ctrl'])
    adapter.integral = packet['controller_memory']['integral']
    adapter.wheelbase, adapter.track, adapter.radius = .60,.54,.12
    adapter.center_limit = .42722137342572125
    adapter.max_curvature = tan(adapter.center_limit)/adapter.wheelbase
    return adapter.compute(*command[:2],*packet['body'][3:5],command[2])


def run():
    prior = read(PRIOR/'AFTERNOON_FORMAL_RESULT.json')
    proof = read(PRIOR/'COMMON07_REMOTE_INDEPENDENT_READBACK.json')
    assert prior['classification']=='TECHNICAL_CENSOR' and proof['release_id']==464700205
    assert proof['all_actual_Git_block_member_whole_index_SHA'] is True
    owner = PRIOR/'assignments/PRIEST/common_07'
    out = owner/'actual'
    physical = out/'PHYSICAL_RECORDS.blocks'
    batch = out/'BATCH_RECORDS.bin'
    result = read(out/'RESULT.json')
    assert prior['result_sha256']==read(owner/'COMPLETION.json')['result_sha256']==sha(out/'RESULT.json')
    assert sha(batch)==result['batch_records']['file_sha256']
    state = PhysicalReader(physical,result['physical']['packed_physical']).arrays(np,full=True)
    setup = read(out/'physics/SETUP.json')
    actuator_ids = setup['actuator_ids']
    frames = []
    with batch.open('rb') as stream:
        view = CompactPaths(out,Reader(stream,byte_cap=batch.stat().st_size),numpy=None,
                            fallback_json=None,fallback_npz=None,fallback_sha=None)
        for tick in (60,65,70):
            stem = f'FILTER_QUERY_{tick//5:04d}'
            msg = view.read_json(out/(stem+'_INPUT.json'))
            saved = view.read_json(out/(stem+'_PROPOSAL.json'))['raw_request']
            values = view.read_json(out/(stem+'_RESULT.json'))['answer']['evidence']
            author = values['AUTHOR_RETURN.json']['candidate']['reply']
            projected = msg['bundle']['projection']
            p = Problem(np,projected,author,arc,geometry,low_speed_gate=True,signed_origin=True)
            z = np.frombuffer(bytes.fromhex(values['PROJECTION_RAW_RETURN.json']['x_bytes_hex']),dtype='<f8')
            full = p.full(z)
            speeds, curves = full[p.vs:p.ks], full[p.ks:]
            packet = msg['frame']['current']['shared_information']['measured_packet']
            body = measured_body(np,state['qpos'][tick],state['qvel'][tick])
            assert np.max(np.abs(np.asarray(body)-packet['body']))<=1e-12
            assert abs(curves[0]-body[4]/body[3])<=1e-12
            assert first_control(speeds,curves,author['gear'])==saved
            previous_request = actuator_request(saved,packet,setup)
            assert np.max(np.abs(state['ctrl'][tick+1,actuator_ids]-previous_request))<=1e-12
            prior_ctrl = packet['controller_memory']['last_ctrl'][:2]
            candidate = departure.steering_transition(saved,tick,body[3],prior_ctrl,curves[1])
            twist(*candidate[:2])
            next_request = actuator_request(candidate,packet,setup)
            old_step = center_angle(*previous_request[:2])-center_angle(*prior_ctrl)
            new_step = center_angle(*next_request[:2])-center_angle(*prior_ctrl)
            old_cycle_step = center_angle(*state['ctrl'][tick+5,actuator_ids[:2]])-center_angle(*prior_ctrl)
            bound = departure.STEERING_STEP_PER_SPEED*abs(body[3])
            assert abs(new_step)<=bound+1e-12
            frames.append(dict(native=tick,measured_yaw_rad_s=body[4],curvature_origin=float(curves[0]),
                curvature_intent=float(curves[1]),old_command=saved,candidate_command=candidate,
                prior_front_targets=prior_ctrl,old_center_step_rad=old_step,candidate_center_step_rad=new_step,
                old_actual_five_tick_center_step_rad=old_cycle_step,center_step_cap_rad=bound))
    terminal = measured_body(np,state['qpos'][75],state['qvel'][75])
    assert abs(terminal[4]) > KMAX*abs(terminal[3])+1e-12
    assert abs(frames[-1]['candidate_center_step_rad']) < abs(frames[-1]['old_actual_five_tick_center_step_rad'])/10
    for velocity in (-.02,.02):
        for curvature in (-KMAX,KMAX):
            v,w,stale = departure.steering_transition([velocity,0.,False],60,velocity,[0.,0.],curvature)
            assert not stale and v==velocity and w*curvature*v>0 and twist(v,w)==(v,w)
    assert departure.steering_transition([.01,.01,False],55,.01,[0.,0.],KMAX)==[.01,0.,False]
    return dict(passed=True,saved_release=464700205,saved_batch_sha256=sha(batch),physical_sha256=sha(physical),
                frames=frames,terminal_body=terminal,measured_yaw_bound=KMAX*abs(terminal[3])+1e-12,
                old_loop_reconstruction_exact=True,first_front_target_reconstruction_exact=True,
                physical_steps=0,solver_calls=0,movement_qualification_passed=False)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True))
