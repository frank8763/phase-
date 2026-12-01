"""Current moving and causal request construction for an adapted PRIEST lane."""

import math

from experiments.manual_four_lane.method_artifacts import verify_shared_frame
from experiments.manual_dec01_remaining.priest_departure import AUTHORIZATIONS as DEPARTURE_AUTHORIZATIONS, TRANSITION_AUTHORIZATION, NIGHT_AUTHORIZATION
from experiments.manual_four_lane.priest_author import CELL_RADIUS, occupied_cells
from experiments.manual_four_lane.priest_projection import (
    AMAX, AUTHOR_SHA, H, KMAX, VMAX, REST_BODY_LIMIT, REST_STEERING_RATE_LIMIT,
    SIGNED_ORIGIN_AUTHORIZATION, digest, reachable_author_path,
)
from experiments.v1487_priest_optimizer_contract.optimizer_request import path_arrays
from experiments.v2176_sccr_common_plant_component.geometry import REQUIRED, feature, support_at


def swept_disk(causal, *, native, sim_time, scan):
    """Use the actual coefficient-source clock and older, decimated updates."""
    if causal is None:
        return None
    if set(causal) != {'source_native_tick', 'source_sim_time', 'periodic'}:
        raise ValueError('PRIEST_CAUSAL_SCHEMA')
    p = causal['periodic']
    if (set(p) != {'omega', 'amplitude', 'last', 'source_tick', 'vertices'}
            or type(p['source_tick']) is not int
            or type(causal['source_native_tick']) is not int
            or not 0 <= p['source_tick'] <= causal['source_native_tick'] <= native
            or causal['source_native_tick'] != scan['native_tick']
            or causal['source_sim_time'] != scan['time']
            or abs(p['last'] - .01*p['source_tick']) > 1e-8
            or not -1e-8 <= sim_time - causal['source_sim_time'] <= .05+1e-8):
        raise ValueError('PRIEST_CAUSAL_SOURCE_CLOCK')
    bounds = support_at(p, sim_time, whole_cycle=True)
    lower, upper = [-bounds[8], -bounds[12]], [bounds[0], bounds[4]]
    if any(low > high for low, high in zip(lower, upper)):
        raise ValueError('PRIEST_CAUSAL_EMPTY_SWEEP')
    return dict(center=[.5*(low+high) for low, high in zip(lower, upper)],
                radius=math.dist(lower, upper)*.5 + .10,
                source_sha256=digest(causal), source_tick=p['source_tick'],
                source_scan_tick=causal['source_native_tick'])


def build(frame, selected, port_identity, source):
    """Bind an author proposal to the exact shared frame and reanchored route."""
    shared = verify_shared_frame(frame, source)
    current, request = frame['current'], frame['request']
    packet = shared['measured_packet']
    native, sim_time = packet['native_tick'], packet['sim_time']
    x, y, yaw, speed, yaw_rate = packet['body']
    lateral = packet['body_lateral']
    gear = current['gear']
    signed_speed = gear*speed
    residual = (
        (SIGNED_ORIGIN_AUTHORIZATION in source or DEPARTURE_AUTHORIZATIONS.intersection(source))
        and -REST_BODY_LIMIT <= signed_speed < 0.
        and abs(lateral) <= REST_BODY_LIMIT
        and abs(yaw_rate) <= REST_BODY_LIMIT
        and all(abs(x) <= REST_STEERING_RATE_LIMIT for x in packet['steering']['velocity'])
        and packet['controller_memory']['last_ctrl'][2:] == [0., 0.]
    )
    if (port_identity['author_sha256'] != AUTHOR_SHA
            or gear not in (-1, 1) or selected['gear'] != gear
            or type(native) is not int or not 0 <= native <= 60000
            or not all(math.isfinite(v) for v in (x, y, yaw, speed, yaw_rate, lateral, sim_time))
            or abs(sim_time - .01*native) > 1e-8
            or not (0 <= signed_speed <= VMAX or residual)
            or abs(yaw_rate) > abs(speed)*KMAX + 1e-12
            or abs(lateral) > .03 or (abs(speed) < 1e-8 and abs(yaw_rate) > 1e-8)):
        raise ValueError('PRIEST_CURRENT_ORIGIN_DOMAIN')
    causal = current['causal']
    if current['public_known'] != request['public_known'] or packet['dynamic_discovered'] != (causal is not None):
        raise ValueError('PRIEST_CURRENT_MAP_OR_DISCOVERY')
    disk = swept_disk(causal, native=native, sim_time=sim_time, scan=shared['causal_scan'])
    known = current['public_known']
    support = None if causal is None else support_at(causal['periodic'], sim_time)
    if min(feature(packet['body'][:3], known, support)[0]) < REQUIRED:
        raise ValueError('PRIEST_CURRENT_FULL_BODY_GEOMETRY_REFUSED')

    cosine, sine = math.cos(yaw), math.sin(yaw)
    rear = [x-.3*cosine, y-.3*sine]
    rear_lateral = lateral-.3*yaw_rate
    world_velocity = [speed*cosine-rear_lateral*sine, speed*sine+rear_lateral*cosine]
    # Zero is a polynomial boundary hint. The physical supervisor consumes
    # the unchanged measured full state and independently checks every command.
    acceleration_hint = [0., 0.]
    rear_state = [*rear, *world_velocity, *acceleration_hint]
    path = reachable_author_path(selected['poses'], rear_state, path_arrays,
                                 signed_initial_speed=signed_speed if residual else None)
    cells = occupied_cells(known, rear)
    if len(cells) != 50 or cells[0][0] <= CELL_RADIUS:
        raise ValueError('PRIEST_CURRENT_STATIC_CELL_DOMAIN')
    origin = dict(kind='PRIEST_ADAPTED_SHARED_CURRENT_ORIGIN', run_id=current['run_id'],
                  common_input_sha256=current['input_sha256'], fixed_origin_native=native,
                  fixed_origin_sim_time=sim_time, rear_pose_world=[*rear, yaw],
                  rear_velocity_world=world_velocity,
                  author_initial_boundary_hint=dict(acceleration_hint_world=acceleration_hint,
                                                    instantaneous_acceleration_measured=False),
                  next_segment=dict(gear=gear),
                  core_identity=dict(author_members=[dict(sha256=AUTHOR_SHA)], port=port_identity))
    if residual:
        origin['signed_initial_speed_m_s'] = signed_speed
    origin['core_identity_sha256'] = digest(origin['core_identity'])
    origin['input_sha256'] = digest(origin)
    radius = CELL_RADIUS if disk is None else disk['radius']
    author = dict(kind='PRIEST_ADAPTED_COMMON_CEM_REQUEST', run_id=origin['run_id'],
                  input_sha256=origin['input_sha256'], port_identity=port_identity,
                  origin_native=native, origin_sim_time=sim_time, gear=gear, path=path,
                  static_points_world=[[cx, cy] for _, _, cx, cy in cells],
                  static_grid_indices=[i for _, i, _, _ in cells],
                  dynamic_points_world=[] if disk is None else [disk['center']],
                  initial_state=rear_state, numpy_seed=0, jax_key=0,
                  constructor_kwargs=dict(a_obs_1=CELL_RADIUS, b_obs_1=CELL_RADIUS,
                                          a_obs_2=radius, b_obs_2=radius, v_max=VMAX, v_min=0.,
                                          a_max=AMAX, num_obs_1=50, num_obs_2=int(disk is not None),
                                          t_fin=H, num=100, num_batch=110, maxiter=1, maxiter_cem=12,
                                          weight_smoothness=1., weight_track=.001, way_point_shape=1000,
                                          v_des=VMAX))
    author['request_sha256'] = digest(author)
    projection = dict(run_id=origin['run_id'], native_tick=native, sim_time=sim_time,
                      gear=gear, body=packet['body'].copy(), public_known=known,
                      causal=causal, author_input_sha256=origin['input_sha256'])
    if {TRANSITION_AUTHORIZATION,NIGHT_AUTHORIZATION}.intersection(source):
        projection['previous_front_steering_rad'] = packet['controller_memory']['last_ctrl'][:2]
    return dict(current=origin, author=author, projection=projection, causal_swept_disk=disk,
                physical_authority=False)
