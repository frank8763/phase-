"""Adapted author PRIEST request/reply seam for the common supervisor."""

import json
from hashlib import sha256
import math
import struct

from experiments.manual_four_lane.method_artifacts import verify_shared_frame
from experiments.manual_dec01_remaining import priest_departure
from experiments.manual_four_lane.priest_author import author_call_body
from experiments.manual_four_lane.priest_projection import (
    IDENTITY, LOW_SPEED_IDENTITY, SIGNED_ORIGIN_AUTHORIZATION, SIGNED_ORIGIN_IDENTITY, digest, project,
)
from experiments.manual_four_lane_batch.priest_current import build
from experiments.manual_four_lane.navigation import MAX_QUERIES
from experiments.v1288_baseline_interface.contract import twist


LOW_SPEED_AUTHORIZATIONS = {
    'runs/manual_dec01_priest_low_speed_production/AUTHORIZATION.json',
    'runs/manual_dec01_priest_low_speed_dependency_production/AUTHORIZATION.json',
}


def projection_identity(source):
    if {priest_departure.TRANSITION_AUTHORIZATION,priest_departure.NIGHT_AUTHORIZATION}.intersection(source):
        return priest_departure.TRANSITION_IDENTITY
    if priest_departure.STRAIGHT_AUTHORIZATION in source:
        return priest_departure.STRAIGHT_IDENTITY
    if priest_departure.AUTHORIZATIONS.intersection(source):
        return priest_departure.IDENTITY
    if SIGNED_ORIGIN_AUTHORIZATION in source:
        return SIGNED_ORIGIN_IDENTITY
    return LOW_SPEED_IDENTITY if LOW_SPEED_AUTHORIZATIONS.intersection(source) else IDENTITY


def public_route_contains(body_path, selected):
    def f32(value):
        return struct.unpack('<f', struct.pack('<f', value))[0]

    tail = [[f32(x + .3*math.cos(yaw)), f32(y + .3*math.sin(yaw))]
            for x, y, yaw in selected['poses'][1:]]
    return bool(tail) and any(body_path[i:i+len(tail)] == tail
                              for i in range(len(body_path) - len(tail) + 1))


def request(frame, selected, port, source, *, sequence):
    shared = verify_shared_frame(frame, source)
    native = shared['native_tick']
    if (frame['current']['method'] != 'PRIEST' or type(sequence) is not int
            or not 0 <= sequence < MAX_QUERIES or type(native) is not int
            or native % 5 or not 0 <= native < 57600):
        raise ValueError('PRIEST_ONLINE_METHOD_SEQUENCE_OR_CADENCE')
    if (selected['gear'] != frame['current']['gear']
            or not public_route_contains(shared['public_body_path'], selected)):
        raise ValueError('PRIEST_ONLINE_PUBLIC_ROUTE_BINDING')
    bundle = build(frame, selected, port, source)
    return dict(sequence=sequence, frame=frame, selected=selected, bundle=bundle)


def frame_ack(message):
    """Match the existing FrameChannel serialization and byte limit."""
    raw = json.dumps(message, allow_nan=False).encode() + b'\n'
    if len(raw) > 1024**2:
        raise ValueError('PRIEST_ONLINE_WIRE_LIMIT')
    return dict(sequence=message['sequence'], bytes=len(raw), sha256=sha256(raw).hexdigest())


def author_runner(filename):
    namespace = {'__file__': str(filename)}
    exec(compile(author_call_body(), str(filename), 'exec', dont_inherit=True), namespace)
    return namespace['run']


def solve(message, *, expected_sequence, source, port, kernel, jnp, jax, np, minimize,
          load, author, budget, author_authority, verify_author, projection_authority,
          record):
    """Serve a request inside the independently admitted, model-free peer."""
    if message != request(message['frame'], message['selected'], port, source,
                          sequence=expected_sequence):
        raise ValueError('PRIEST_ONLINE_REQUEST_RECONSTRUCTION')
    ack = frame_ack(message)
    bundle = message['bundle']
    result = author(bundle['author'], current=bundle['current'], kernel=kernel, jnp=jnp,
                    jax=jax, np=np, budget=budget, authority=author_authority,
                    verify_fresh=verify_author)
    record('AUTHOR_RETURN.json', result)
    projection_version = projection_identity(source)
    departure = projection_version in (priest_departure.IDENTITY, priest_departure.STRAIGHT_IDENTITY,
                                       priest_departure.TRANSITION_IDENTITY)
    projected = project(bundle['projection'], result['candidate']['reply'], np=np,
                        minimize=minimize, load=load, admission=projection_authority,
                        record=record, low_speed_gate=projection_version != IDENTITY,
                        signed_origin=projection_version == SIGNED_ORIGIN_IDENTITY or departure,
                        departure=departure, straight_departure=projection_version == priest_departure.STRAIGHT_IDENTITY,
                        steering_transition=projection_version == priest_departure.TRANSITION_IDENTITY)
    return reply(message, projected, ack=ack)


def reply(message, projection, *, ack):
    if ack != frame_ack(message):
        raise ValueError('PRIEST_ONLINE_REQUEST_ACK')
    return dict(transport_ack=ack, request_sha256=digest(message), projection=projection,
                physical_authority=False)


def proposal(message, answer, *, identity=IDENTITY):
    """Accept only a bound proposal. The common supervisor retains admission."""
    projection = answer['projection']
    if (answer != reply(message, projection, ack=answer['transport_ack'])
            or projection['identity'] != identity
            or projection['physical_safety_certified'] is not False
            or projection['unmodified_author_method'] is not False
            or projection['author_core_executed'] is not True
            or projection['whole_navigation_passed'] is not False
            or projection['projection_calls'] != 1):
        raise ValueError('PRIEST_ONLINE_PEER_RESULT_IDENTITY')
    value = projection['proposal']
    if projection['passed'] is False and value is None:
        return None
    origin = message['frame']['current']
    if (projection['passed'] is not True or value['identity'] != identity
            or value['origin_native'] != origin['native']
            or value['actual_execution_permitted'] is not False):
        raise ValueError('PRIEST_ONLINE_PROPOSAL_ORIGIN_OR_AUTHORITY')
    control = value['raw_request']
    if type(control) is not list or len(control) != 3 or control[2] is not False:
        raise ValueError('PRIEST_ONLINE_COMMAND_SCHEMA')
    speed, yaw_rate = twist(*control[:2])
    if abs(speed) > .1 or abs(yaw_rate) > abs(speed)/1.32 + 1e-12:
        raise ValueError('PRIEST_ONLINE_STRICT_COMMAND_DOMAIN')
    if identity in (SIGNED_ORIGIN_IDENTITY, priest_departure.IDENTITY, priest_departure.STRAIGHT_IDENTITY,
                    priest_departure.TRANSITION_IDENTITY) and speed*origin['gear'] < 0.:
        raise ValueError('PRIEST_ONLINE_COMMAND_OPPOSES_SELECTED_GEAR')
    return dict(value, input_sha256=origin['input_sha256'], method='PRIEST')


class OnlineControl:
    """Bind sequential observations and replies before returning a proposal."""

    def __init__(self, *, run_id, source, port, exchange, save):
        self.run_id = run_id
        self.source = source
        self.port = port
        self.exchange = exchange
        self.save = save
        self.sequence = 0
        self.last_native = None
        self.poisoned = False

    def propose(self, frame, selected):
        if self.poisoned or frame['current']['run_id'] != self.run_id:
            raise ValueError('PRIEST_ONLINE_EPISODE_OR_UNCLOSED_QUERY')
        native = frame['current']['native']
        if self.last_native is not None and native <= self.last_native:
            raise ValueError('PRIEST_ONLINE_STALE_FRAME')
        message = request(frame, selected, self.port, self.source, sequence=self.sequence)
        self.poisoned = True
        self.save(f'FILTER_QUERY_{self.sequence:04d}_INPUT.json', message)
        answer = self.exchange(message)
        self.save(f'FILTER_QUERY_{self.sequence:04d}_RESULT.json', answer)
        result = proposal(message, answer, identity=projection_identity(self.source))
        self.last_native = native
        self.sequence += 1
        self.poisoned = False
        return result
