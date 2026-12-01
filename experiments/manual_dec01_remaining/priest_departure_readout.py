"""Check the launch setpoint at the actual adapter and saved PRIEST boundary."""

from hashlib import sha256
import json
from math import tan
from pathlib import Path

import numpy as np

from experiments.manual_dec01_remaining.priest_departure import drive_setpoint
from experiments.manual_dec01_remaining.priest_interrupted_prefix import UnsealedPrefix
from experiments.manual_four_lane.priest_projection import KMAX, VMAX
from experiments.manual_four_lane_batch.compact_paths import CompactPaths
from experiments.v1288_baseline_interface.contract import twist
from experiments.v805_static_five_continuation.actuator_commands import CommandMap
from experiments.v958_hold_steering_contract import vehicle_control


REPO = Path(__file__).resolve().parents[2]
PRIOR = REPO/'runs/manual_dec01_priest_signed_origin_production'


def adapter_outputs(command, packet, setup):
    # Reuse the exact compute method, actual recorded drive bounds and actual
    # controller memory without constructing a vehicle or touching its state.
    adapter = object.__new__(vehicle_control.Adapter)
    adapter.commands = object.__new__(CommandMap)
    adapter.commands.lower, adapter.commands.upper = np.asarray(setup['limits']).T.copy()
    adapter.commands.rate = .08*np.asarray(setup['slew_per_second'])
    adapter.dt = setup['dt']
    adapter.last = np.asarray(packet['controller_memory']['last_ctrl'])
    adapter.integral = packet['controller_memory']['integral']
    adapter.wheelbase, adapter.track, adapter.radius = .60, .54, .12
    adapter.max_curvature = tan(.42722137342572125)/adapter.wheelbase
    output = adapter.compute(*command[:2], *packet['body'][3:5], command[2])
    return adapter.mode, output.tolist()


def run():
    out = PRIOR/'assignments/PRIEST/common_06/actual'
    batch = out/'BATCH_RECORDS.bin'
    saved = json.loads((PRIOR/'FORMAL_INTERRUPTED_PREFIX.json').read_bytes())
    setup = json.loads((out/'physics/SETUP.json').read_bytes())
    adapter_sha = sha256(Path(vehicle_control.__file__).read_bytes()).hexdigest()
    assert adapter_sha == setup['adapter_source_sha256']
    assert sha256(batch.read_bytes()).hexdigest() == saved['batch_records']['sha256']
    before_modes, after_modes = [], []
    with batch.open('rb') as stream:
        reader = UnsealedPrefix(stream, batch.stat().st_size)
        records = CompactPaths(out, reader, numpy=None, fallback_npz=None, fallback_json=None, fallback_sha=None)
        for i, name in enumerate(reader.names('FILTER_QUERY_*_PROPOSAL.json')):
            row = records.read_json(out/name)
            packet = records.read_json(out/f"cycle_{row['origin_native']:06d}_origin.json")['receipt']['packet']
            gear = records.read_json(out/f'FILTER_QUERY_{i:04d}_ROUTE.json')['selected']['gear']
            original = row['raw_request']
            proposed = drive_setpoint(original, gear=gear, measured_speed=packet['body'][3])
            v, w = twist(*proposed[:2])
            assert abs(v)<=VMAX and abs(w)<=abs(v)*KMAX+1e-12 and proposed[2] is False
            before_mode, before = adapter_outputs(original, packet, setup)
            after_mode, after = adapter_outputs(proposed, packet, setup)
            before_modes.append(before_mode)
            after_modes.append(after_mode)
            if not i:
                start = dict(previous_proposal=original, qualified_command_only=proposed,
                             before_native_actuator_request=before, after_native_actuator_request=after)
                assert before[2:] == [0.,0.] and min(after[2:]) > 0. and v == .005
    assert len(before_modes) == len(after_modes) == saved['complete_proposals_and_replies'] == 232
    assert set(before_modes) == {'BRAKING_HOLD'}
    assert all(mode == 'DRIVING' for mode in after_modes)
    for no_change, measured in (([0.,0.,False],0.),([.002,.0,False],.003),([.003,.0,False],-.0031),
                                ([.006,.0,False],.0),([-.001,.0,False],.0)):
        assert drive_setpoint(no_change, gear=1, measured_speed=measured) is no_change
    reverse = drive_setpoint([-.002,-.000001,False],gear=-1,measured_speed=0.)
    assert reverse == [-.005,-.0000025,False] and twist(*reverse[:2]) == tuple(reverse[:2])
    return dict(start, saved_proposals=len(before_modes), originally_driving=before_modes.count('DRIVING'),
                revised_driving=after_modes.count('DRIVING'), actual_adapter_source_sha256=adapter_sha,
                saved_batch_sha256=saved['batch_records']['sha256'], native_steps=0, optimizer_calls=0,
                movement_qualified=False, drive_threshold_m_s=.005, reference_acceleration_m_s2=.1)


if __name__ == '__main__':
    print(json.dumps(run(),sort_keys=True))
