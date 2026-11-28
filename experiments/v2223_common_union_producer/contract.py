"""Typed join used by the prospective shared sampler; no sensor/policy calls."""
import copy
import hashlib
import json
import math
import struct

UNITS = 'virtual_steer_rad_and_wheel_rad_s'
BLOCKS = {'core_lidar36_raw_m':36, 'rendered_depth24':24,
          'phase6_lidar32':32, 'phase7_depth15':15,
          'phase17_lidar32':32, 'phase17_depth15':15}

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()

def finite(values, size):
    assert type(values) is list and len(values)==size, 'SHAPE'
    assert all(type(v) in (int,float) and math.isfinite(v) for v in values), 'FINITE'
    raw=struct.pack('<'+'f'*size, *values)
    assert all(math.isfinite(v) for v in struct.unpack('<'+'f'*size,raw)), 'FLOAT32_OVERFLOW'

def body_path(route):
    assert type(route) is list and 2<=len(route)<=10000, 'COMMON_ROUTE_SIZE'
    for row in route:
        finite(row,4)
        assert row[3] in (-1,1), 'ROUTE_GEAR'
    return [list(struct.unpack('<2f',struct.pack('<2f',p[0]+.3*math.cos(p[2]),p[1]+.3*math.sin(p[2])))) for p in route]

def validate_history(previous, *, episode_id, native, applied_rows):
    assert set(previous)=={'virtual_action','units','commit','episode_id'}, 'TYPED_VIRTUAL_HISTORY_REQUIRED'
    assert previous['units']==UNITS and previous['episode_id']==episode_id, 'HISTORY_UNITS_OR_EPISODE'
    finite(previous['virtual_action'],2)
    commit=previous['commit']
    if native==0:
        assert previous['virtual_action']==[0.,0.] and commit is None and applied_rows==[], 'INITIAL_HISTORY'
    else:
        assert type(commit) is dict and commit['episode_id']==episode_id, 'COMMIT_EPISODE'
        assert commit['origin_native']==native-5 and commit['end_native']==native, 'COMMIT_NATIVE'
        assert type(applied_rows) is list and len(applied_rows)==5, 'COMPLETE_PREFIX_REQUIRED'
        for i,row in enumerate(applied_rows):
            assert row['before_native']==native-5+i and row['applied'] is True, 'APPLIED_PREFIX_ORDER'
        assert digest(applied_rows)==commit['applied_prefix_sha256'], 'APPLIED_PREFIX_SHA'
        # Raw virtual proposal/forward mapping must additionally be authenticated
        # by the future controller/driver. Matching metadata is insufficient.

def packet(*,receipt,route,goal,waypoint,previous,applied_rows,episode_id,blocks,producer_proof):
    p=receipt['packet']; k=p['native_tick']
    assert type(k) is int and k>=0 and k%5==0, 'NATIVE'
    assert math.isfinite(p['sim_time']) and abs(p['sim_time']-.01*k)<=1e-8, 'CLOCK'
    assert digest(p)==receipt['packet_sha256'], 'ORIGIN_SHA'
    assert receipt['scan']['native_tick']==k and receipt['scan']['time']==p['sim_time'], 'SCAN_ORIGIN'
    finite(p['body'],5); finite(goal,2)
    path=body_path(route)
    assert type(waypoint) is int and 0<=waypoint<len(path), 'WAYPOINT'
    validate_history(previous,episode_id=episode_id,native=k,applied_rows=applied_rows)
    assert set(blocks)==set(BLOCKS), 'ALL_SENSOR_BLOCKS_REQUIRED'
    for name,size in BLOCKS.items():
        finite(blocks[name],size)
        upper=5. if name=='core_lidar36_raw_m' else 1.
        assert all(0<=v<=upper for v in blocks[name]), 'SENSOR_DOMAIN'
    assert producer_proof['native']==k and producer_proof['previous_action_units']==UNITS
    assert producer_proof['episode_id']==episode_id and producer_proof['previous_action_commit']==previous['commit']
    result=dict(native=k,sim_time=p['sim_time'],body=copy.deepcopy(p['body']),
                goal_xy=copy.deepcopy(goal),path_world=path,wp_index=waypoint,
                previous_body_command=copy.deepcopy(previous['virtual_action']),
                producer_proof=copy.deepcopy(producer_proof),**copy.deepcopy(blocks))
    return result
