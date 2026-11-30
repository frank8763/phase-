"""Bind the common static start to author CEM and the full-body projector."""

import hashlib
import math
from pathlib import Path

from experiments.manual_four_lane.priest_projection import (
    AMAX, AUTHOR_SHA, H, VMAX, digest, reachable_author_path,
)
from experiments.v1487_priest_optimizer_contract.optimizer_request import path_arrays
from experiments.v2176_sccr_common_plant_component.geometry import REQUIRED, feature


ROOT = Path(__file__).resolve().parents[2]
AUTHOR_CALL = ROOT / 'experiments/v2121_priest_geometric_vehicle/optimizer_call.py'
AUTHOR_CALL_SHA = '1102a8ad98696f817ca2c38f330f190aace65e50e59099673ba834bb070fd2c0'
CELL_SIZE = .05
CELL_RADIUS = CELL_SIZE / math.sqrt(2.)


def occupied_cells(known, rear):
    """Use the existing 20/50 CEM subsets of actual static occupancy cells."""
    cells = []
    for row in range(200):
        y = -5. + (row + .5) * CELL_SIZE
        for col in range(200):
            x = -5. + (col + .5) * CELL_SIZE
            occupied = row in (0, 199) or col in (0, 199)
            occupied |= any(abs(x-cx) <= hx+CELL_SIZE/2 and
                            abs(y-cy) <= hy+CELL_SIZE/2
                            for cx, cy, hx, hy in known['known_rectangles'])
            occupied |= any(math.hypot(max(abs(x-cx)-CELL_SIZE/2, 0.),
                                       max(abs(y-cy)-CELL_SIZE/2, 0.)) <= radius
                            for cx, cy, radius in known['known_circles'])
            if occupied:
                cells.append((math.dist((x, y), rear), 200*row+col, x, y))
    return sorted(cells)[:50]


def common_static_start(frame, route, port_identity):
    """Build both requests for the actual stationary, pre-discovery origin."""
    current, registered = frame['current'], frame['request']
    shared = current['shared_information']
    packet = shared['measured_packet']
    known = registered['public_known']
    if (registered['request_sha256'] != digest({k: v for k, v in registered.items() if k != 'request_sha256'})
            or current['input_sha256'] != digest({k: v for k, v in current.items() if k != 'input_sha256'})
            or registered['input_sha256'] != current['input_sha256']
            or registered['shared_information_sha256'] != digest(shared)
            or shared['origin_packet_sha256'] != digest(packet)
            or known != current['public_known']
            or port_identity['author_sha256'] != AUTHOR_SHA):
        raise ValueError('PRIEST_COMMON_ORIGIN_IDENTITY')
    x, y, yaw, speed, yaw_rate = packet['body']
    if (packet['dynamic_discovered'] or current['causal'] is not None
            or packet['native_tick'] != 0 or packet['sim_time'] != 0.
            or (speed, yaw_rate, packet['body_lateral']) != (0., 0., 0.)
            or current['pose'] != [x, y, yaw] or current['gear'] not in (-1, 1)):
        raise ValueError('PRIEST_STATIC_START_REQUIRES_REAL_STATIONARY_PRE_DISCOVERY')
    rear = (x-.3*math.cos(yaw), y-.3*math.sin(yaw))
    poses = []
    for px, py, yaw_at_pose, gear in route['original_virtual_rear_path']:
        if gear != current['gear']:
            break
        poses.append([px, py, yaw_at_pose])
    if route['body_center_polyline'] != shared['public_body_path']:
        raise ValueError('PRIEST_COMMON_ROUTE_IDENTITY')
    full_clearance = min(feature(packet['body'][:3], known)[0])
    if full_clearance < REQUIRED:
        raise ValueError('PRIEST_INITIAL_FULL_BODY_GEOMETRY_REFUSED')
    rear_state = [*rear, 0., 0., 0., 0.]
    path = reachable_author_path(poses, rear_state, path_arrays)
    cells = occupied_cells(known, rear)
    if len(cells) != 50 or cells[0][0] <= CELL_RADIUS:
        raise ValueError('PRIEST_STATIC_CELL_DOMAIN')
    hint = dict(acceleration_hint_world=[0., 0.], instantaneous_acceleration_measured=False)
    author_origin = dict(kind='PRIEST_ADAPTED_COMMON_STATIC_START', run_id=current['run_id'],
                         common_input_sha256=current['input_sha256'], fixed_origin_native=0,
                         fixed_origin_sim_time=0., rear_pose_world=[*rear, yaw],
                         rear_velocity_world=[0., 0.], author_initial_boundary_hint=hint,
                         next_segment=dict(gear=current['gear']),
                         core_identity=dict(author_members=[dict(sha256=AUTHOR_SHA)], port=port_identity))
    author_origin['core_identity_sha256'] = digest(author_origin['core_identity'])
    author_origin['input_sha256'] = digest(author_origin)
    # CEM translation sees occupied cell disks. The full robot footprint,
    # causal contract, and complete stop checks remain downstream requirements.
    author = dict(kind='PRIEST_ADAPTED_COMMON_CEM_REQUEST', run_id=current['run_id'],
                  input_sha256=author_origin['input_sha256'], port_identity=port_identity,
                  origin_native=0, origin_sim_time=0., gear=current['gear'], path=path,
                  static_points_world=[[cx, cy] for _, _, cx, cy in cells],
                  static_grid_indices=[index for _, index, _, _ in cells], dynamic_points_world=[],
                  initial_state=rear_state, numpy_seed=0, jax_key=0,
                  constructor_kwargs=dict(a_obs_1=CELL_RADIUS, b_obs_1=CELL_RADIUS,
                                         a_obs_2=CELL_RADIUS, b_obs_2=CELL_RADIUS,
                                         v_max=VMAX, v_min=0., a_max=AMAX, num_obs_1=50,
                                         num_obs_2=0, t_fin=H, num=100, num_batch=110,
                                         maxiter=1, maxiter_cem=12, weight_smoothness=1.,
                                         weight_track=.001, way_point_shape=1000, v_des=VMAX))
    author['request_sha256'] = digest(author)
    projection = dict(run_id=current['run_id'], native_tick=0, sim_time=0.,
                      gear=current['gear'], body=packet['body'].copy(), public_known=known,
                      causal=None, author_input_sha256=author_origin['input_sha256'])
    return dict(current=author_origin, author=author, projection=projection,
                initial_full_body_clearance_m=full_clearance,
                initial_cell_clearance_m=cells[0][0]-CELL_RADIUS, physical_authority=False)


def author_call_body():
    """Prepare the exact old CEM call graph for a fresh authority callback."""
    raw = AUTHOR_CALL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != AUTHOR_CALL_SHA:
        raise ValueError('PRIEST_AUTHOR_CALL_SOURCE_CHANGED')
    text = raw.decode()
    start = text.index(' # A future isolated worker')
    end = text.index(' clean=dict(request)', start)
    signature = 'budget,authority):'
    if text.count(signature) != 1:
        raise ValueError('PRIEST_AUTHOR_CALL_SIGNATURE_CHANGED')
    text = text[:start] + ' verify_fresh(authority,current,request)\n' + text[end:]
    return text.replace(signature, 'budget,authority,verify_fresh):', 1)
