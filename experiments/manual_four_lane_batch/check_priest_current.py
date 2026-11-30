"""Verify the moving request seam and a separate real causal packet."""

from hashlib import sha256
import json
import math
from pathlib import Path

from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.manual_four_lane_batch.check_saved_batch import load
from experiments.manual_four_lane_batch.priest_current import build, swept_disk


ROOT = Path(__file__).resolve().parents[2]


def run():
    groups, _ = load()
    source = load_snapshot(ROOT/'runs/manual_four_lane_production_wire/FROZEN_SOURCE_INPUTS.json.gz')['files']
    last = ROOT/'runs/manual_priest_real_static_cem_source/qualification/PRIEST/actual/ACTUAL_REQUESTS.json'
    identity = json.loads(last.read_bytes())['author']['port_identity']
    moving = stationary = 0
    for i, records in sorted(groups.items()):
        frame = json.loads(records[f'FILTER_QUERY_{i:04d}_INPUT.json'])
        selected = json.loads(records[f'FILTER_QUERY_{i:04d}_ROUTE.json'])['selected']
        result = build(frame, selected, identity, source)
        assert result['author']['origin_native'] == 5*i
        assert result['author']['constructor_kwargs']['num_obs_2'] == 0
        assert not result['physical_authority']
        moving += int(math.hypot(*result['current']['rear_velocity_world']) > 0)
        stationary += int(math.hypot(*result['current']['rear_velocity_world']) == 0)

    artifact = ROOT/'runs/v1479_retirement_scope_binding/first_event/CAUSAL_PREDICTION_MODEL.json'
    raw = artifact.read_bytes()
    original = json.loads(raw)
    p = {k:original['periodic'][k] for k in ('omega', 'amplitude', 'last', 'source_tick', 'vertices')}
    source_tick = p['source_tick']
    scan = dict(native_tick=source_tick, time=p['last'])
    causal = dict(periodic=p, source_native_tick=source_tick, source_sim_time=scan['time'])
    disk = swept_disk(causal, native=source_tick, sim_time=scan['time'], scan=scan)
    worst = 0.
    for i in range(512):
        t = i*2*math.pi/512
        bounds = []
        for axis in (0, 4):
            vals = [c+a*math.sin(t)+b*math.cos(t) for c,a,b in p['vertices'][axis]]
            bounds.append((min(vals), max(vals)))
        worst = max(worst, *(math.dist((x,y), disk['center']) + .10
                             for x in bounds[0] for y in bounds[1]))
    assert worst <= disk['radius']
    try:
        swept_disk(dict(causal, source_native_tick=source_tick+1),
                   native=source_tick, sim_time=scan['time'], scan=scan)
    except ValueError as e:
        assert str(e) == 'PRIEST_CAUSAL_SOURCE_CLOCK'
    else:
        raise AssertionError('PRIEST_ACCEPTED_FUTURE_OBSERVATION')
    return dict(stationary_frames=stationary, moving_actual_frames=moving,
                historical_dynamic_sha256=sha256(raw).hexdigest(),
                separate_historical_dynamic_source=True, disk=disk, sampled_max_radius=worst,
                future_timestamp_rejected=True, model_calls=0, optimizer_calls=0,
                production_provider_qualified=False)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))
