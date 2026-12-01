"""Verify PRIEST's saved proposals independently of the optimizer process."""

from hashlib import sha256
import json
from math import atan, cos, sin, tan

from experiments.manual_dec01_remaining import priest_departure, priest_online
from experiments.manual_dec01_remaining.priest_transport import projection_input_receipt
from experiments.manual_four_lane.priest_projection import (
    IDENTITY, KMAX, MIN_ROTATING_SPEED, REST_BODY_LIMIT, SIGNED_ORIGIN_IDENTITY, Problem, first_control,
)
from experiments.v1288_baseline_interface.contract import twist
from experiments.v2176_sccr_common_plant_component import geometry
from experiments.v2177_priest_vector_orientation.collocation import arc


def audit_departure(np, nav, states, commands, normal, stop_covered, out, read):
    from context import DEPARTURE_QUALIFICATION, SOURCE

    _, queries = priest_departure.qualification(SOURCE.name)
    n = 5*queries
    if (not DEPARTURE_QUALIFICATION or nav['normal_native'] != n or nav['complete_zero_stop_native'] != 2200
            or nav['continuous_current_queries'] != queries
            or nav['whole_goal_with_original_stop'] or normal != set(range(n))
            or stop_covered != set(range(n,n+2200)) or len(states) != n+2201
            or not np.array_equal(commands[n:][:,[1,2,5]], np.zeros((2200,3)))):
        raise ValueError('PRIEST_DEPARTURE_AUDIT_CAPTURE_AND_STOP')
    gear = read(out/'FILTER_QUERY_0000_ROUTE.json')['selected']['gear']
    if any(read(out/f'FILTER_QUERY_{i:04d}_ROUTE.json')['selected']['gear'] != gear
           for i in range(queries)):
        raise ValueError('PRIEST_DEPARTURE_AUDIT_GEAR')
    if np.max(gear*commands[:n,1]) < MIN_ROTATING_SPEED:
        raise ValueError('PRIEST_DEPARTURE_AUDIT_NO_ADMITTED_DRIVE')
    # The generic audit binds states to physical qpos/qvel and N+1 replay.
    start, finish = states[0], states[n]
    expected = nav['departure']
    dx, dy = float(finish[0]-start[0]), float(finish[1]-start[1])
    forward_distance = gear*(dx*cos(float(start[2]))+dy*sin(float(start[2])))
    forward_speed = gear*float(finish[3])
    passed = (abs(float(start[3])) <= REST_BODY_LIMIT
              and forward_distance >= priest_departure.MINIMUM_FORWARD_DISPLACEMENT_M
              and forward_speed >= priest_departure.MINIMUM_FORWARD_SPEED_M_S)
    transition = SOURCE.name in priest_departure.TRANSITION_ROOTS
    turn_commands = 0
    if transition:
        turn_commands = int(np.count_nonzero(commands[60:n:5,2]))
        origins = [read(out/f'cycle_{tick:06d}_origin.json')['receipt']['packet']['body'] for tick in range(60,n+1,5)]
        passed = bool(passed and turn_commands and all(abs(body[4])<=KMAX*abs(body[3])+1e-12 for body in origins))
        if expected['nonzero_turn_commands'] != turn_commands:
            raise ValueError('PRIEST_TRANSITION_AUDIT_ACTUAL_TURN_COUNT')
    if (expected['passed'] is not passed or nav['passed'] is not passed
            or abs(expected['forward_distance_m']-forward_distance) > 1e-8
            or abs(expected['forward_speed_m_s']-forward_speed) > 1e-8):
        raise ValueError('PRIEST_DEPARTURE_AUDIT_MOVEMENT')
    return dict(passed=passed,forward_distance_m=forward_distance,forward_speed_m_s=forward_speed,
                nonzero_turn_commands=turn_commands,
                normal_native=n,stop_native=2200,original_admission_and_replay_required=True)


def verify_reply(np, message, wrapper, *, source=None):
    value = wrapper['answer']
    answer = value['reply']
    if wrapper['passed'] is not True or wrapper['transport_ack'] != answer['transport_ack']:
        raise ValueError('PRIEST_AUDIT_ACK')
    identity = priest_online.projection_identity(source if source is not None else {})
    low_speed_gate = identity != IDENTITY
    departure = identity in (priest_departure.IDENTITY, priest_departure.STRAIGHT_IDENTITY,
                             priest_departure.TRANSITION_IDENTITY)
    signed_origin = identity == SIGNED_ORIGIN_IDENTITY or departure
    proposal = priest_online.proposal(message, answer, identity=identity)
    bundle = message['bundle']
    evidence = value['evidence']
    author_return = evidence['AUTHOR_RETURN.json']
    author = author_return['candidate']['reply']
    original = bundle['author']
    if (set(evidence) != {'AUTHOR_RETURN.json', 'PROJECTION_INPUT.json',
                         'PROJECTION_ATTEMPT.json', 'PROJECTION_RAW_RETURN.json'}
            or author['input_sha256'] != original['input_sha256']
            or author['origin_native'] != original['origin_native']
            or author['origin_sim_time'] != original['origin_sim_time']
            or author['run_id'] != original['run_id'] or author['gear'] != original['gear']
            or author_return['optimizer_request_sha256'] != original['request_sha256']
            or author_return['ported_source_sha256'] != original['port_identity']['ported_sha256']):
        raise ValueError('PRIEST_AUDIT_AUTHOR_BINDING')
    counts = author['optimizer_accounting']
    stage_names = ('CONSTRUCTOR', 'WARM_GUESS', 'INITIAL_GUESS', 'CEM')
    stages = value['stages']
    if (len(stages) != 2*len(stage_names)
            or counts['optimizer_calls'] != 1 or counts['iterations_completed'] != 12
            or counts['inflight_unknown'] is not False
            or counts['author_core_source_sha256'] != original['port_identity']['author_sha256']
            or stages[-1]['counts'] != author_return['work_accounting']):
        raise ValueError('PRIEST_AUDIT_AUTHOR_ACCOUNTING')
    for i, stage in enumerate(stage_names):
        begin, end = stages[2*i:2*i+2]
        if (begin['phase'] != 'DISPATCH_STARTED' or begin['pending_stage'] != stage
                or end['phase'] != 'SYNCHRONIZED_RETURN' or end['completed_stage'] != stage
                or end['pending_stage'] is not None or end['counts']['inflight_unknown'] is not False):
            raise ValueError('PRIEST_AUDIT_AUTHOR_STAGE_ORDER')
    projection = bundle['projection']
    problem = Problem(np, projection, author, arc, geometry,
                      low_speed_gate=low_speed_gate, signed_origin=signed_origin)
    rebuilt = dict(request=projection, author=author, initial=problem.initial.tolist(),
                   maximum_calls=1, physical_authority=False)
    if (evidence['PROJECTION_INPUT.json'] != projection_input_receipt(rebuilt)
            or evidence['PROJECTION_ATTEMPT.json'] != dict(calls=1, inflight=True,
                                                         identity=identity)):
        raise ValueError('PRIEST_AUDIT_PROJECTION_INPUT')
    raw = evidence['PROJECTION_RAW_RETURN.json']
    if raw['calls'] != 1 or raw['x_dtype'] != 'float64' or raw['x_shape'] != list(problem.initial.shape):
        raise ValueError('PRIEST_AUDIT_PROJECTION_RETURN')
    coords = np.frombuffer(bytes.fromhex(raw['x_bytes_hex']), dtype='<f8')
    check = problem.evaluate(coords)
    lo, hi = problem.bounds()
    clearance = float(check['minimum_clearance'])
    residual = float(abs(check['equalities']).max())
    eligible = bool(raw['success'] and raw['status'] == 0 and residual <= 1e-8
                    and check['inequalities'].min() >= -1e-8 and clearance >= geometry.REQUIRED
                    and (coords >= lo).all() and (coords <= hi).all())
    if eligible:
        gear = author['gear']
        command = first_control(check['speeds'], check['curvatures'], gear)
        if (departure and 0.0 < gear*command[0] < MIN_ROTATING_SPEED
                and -REST_BODY_LIMIT <= gear*projection['body'][3] < gear*command[0]):
            command = [gear*MIN_ROTATING_SPEED, gear*MIN_ROTATING_SPEED*(command[1]/command[0]), False]
        if identity == priest_departure.STRAIGHT_IDENTITY and 0 <= projection['native_tick'] < priest_departure.QUALIFICATION_NATIVE:
            command[1] = 0.0
        if identity == priest_departure.TRANSITION_IDENTITY:
            if projection['native_tick'] < priest_departure.QUALIFICATION_NATIVE or abs(command[0]) < MIN_ROTATING_SPEED:
                command[1] = 0.0
            else:
                left,right = projection['previous_front_steering_rad']
                l,r = tan(left),tan(right)
                previous = atan(.60*.5*(l/(.60+.27*l)+r/(.60-.27*r)))
                desired = atan(.60*check['curvatures'][1])
                step = priest_departure.STEERING_STEP_PER_SPEED*abs(projection['body'][3])
                angle = previous+max(-step,min(step,desired-previous))
                command[1] = command[0]*max(-KMAX,min(KMAX,tan(angle)/.60))
        if signed_origin and command[0]*author['gear'] < 0.:
            eligible = False
        if low_speed_gate:
            try:
                twist(*command[:2])
            except ValueError:
                eligible = False
    reported = answer['projection']
    if (eligible != (proposal is not None)
            or abs(clearance-reported['minimum_sampled_clearance']) > 1e-10
            or abs(residual-reported['maximum_equality_residual']) > 1e-10):
        raise ValueError('PRIEST_AUDIT_CONSTRAINTS_OR_ELIGIBILITY')
    if eligible and proposal['raw_request'] != command:
        raise ValueError('PRIEST_AUDIT_COMMAND_FROM_PROJECTED_TRAJECTORY')
    return proposal


def verify_origin_refusal(message, frame, selected, port, source, sequence):
    expected = dict(sequence=sequence,frame=frame,error='PRIEST_CURRENT_ORIGIN_DOMAIN',sent_to_peer=False)
    if message != expected:
        raise ValueError('PRIEST_AUDIT_ORIGIN_REFUSAL_BOUNDARY')
    try:
        priest_online.request(frame,selected,port,source,sequence=sequence)
    except ValueError as error:
        if str(error) != message['error']:
            raise
    else:
        raise ValueError('PRIEST_AUDIT_RECONSTRUCTION_ACCEPTED_REFUSED_ORIGIN')


def audit_queries(np, out, task, source, records, read, load, causal, known, scans, normal, commands, *, fixed_stop):
    from context import C
    from experiments.manual_four_lane.assembly import shared_frame
    from experiments.manual_dec01_remaining.priest_transport import selected_port

    bundle_port = None
    tracker = causal.Evidence(known)
    pending_scans = iter(sorted(scans.items()))
    pending = next(pending_scans, None)
    covered = set()
    processed = initial_frames = 0
    inputs = sorted(records.glob('FILTER_QUERY_*_INPUT.json'))
    refusals = sorted(records.glob('FILTER_QUERY_*_ORIGIN_REFUSAL.json'))
    if refusals and (len(refusals)!=1 or fixed_stop or not priest_departure.ORIGIN_REFUSAL_AUTHORIZATIONS.intersection(source)):
        raise ValueError('PRIEST_AUDIT_TERMINAL_ORIGIN_REFUSAL_SCOPE')
    for i, path in enumerate(inputs+refusals):
        stem = f'FILTER_QUERY_{i:04d}'
        refused = i==len(inputs)
        if path.name != stem+('_ORIGIN_REFUSAL.json' if refused else '_INPUT.json'):
            raise ValueError('PRIEST_AUDIT_QUERY_SEQUENCE')
        message = read(path)
        k = message['frame']['current']['native']
        receipt = read(out/f'cycle_{k:06d}_origin.json')['receipt']
        row = read(out/(stem+'_ROUTE.json'))
        plan = read(out/f"FILTER_PLAN_{row['plan']:02d}.json")
        selected = row['selected']
        if load('PRIEST_audit_reanchor', C/'nominal.py').reanchor(receipt['packet'], plan['segments'][row['segment']]) != selected:
            raise ValueError('PRIEST_AUDIT_REANCHORED_ROUTE')
        while pending is not None and pending[0] <= k:
            tracker.update(pending[1])
            pending = next(pending_scans, None)
        dynamic = None if tracker.first is None else dict(source_native_tick=tracker.last_scan['native_tick'],
            source_sim_time=tracker.last_scan['time'], periodic=tracker.periodic.snapshot())
        fresh = load('PRIEST_audit_current_request', C/'current_request.py').build(
            np, receipt, None, selected, source, run_id=task['run_id'], causal=dynamic)
        frame = shared_frame(fresh, receipt, read(out/f'SCCR_UNION_{k:06d}.json'), np, source)
        if bundle_port is None:
            bundle_port = selected_port(source)
        if refused:
            if (any(tick >= k for tick in normal)
                    or any(records.exists(out/(stem+suffix)) for suffix in ('_WIRE.json','_RESULT.json','_PROPOSAL.json'))):
                raise ValueError('PRIEST_AUDIT_ORIGIN_REFUSAL_BOUNDARY')
            verify_origin_refusal(message,frame,selected,bundle_port,source,i)
            continue
        if priest_online.request(frame, selected, bundle_port, source, sequence=i) != message:
            raise ValueError('PRIEST_AUDIT_EXACT_SHARED_REQUEST')
        if fixed_stop:
            if i or k or normal or any(records.exists(out/(stem+suffix)) for suffix in
                                      ('_WIRE.json','_RESULT.json','_PROPOSAL.json')):
                raise ValueError('PRIEST_FIXED_STOP_MUST_ONLY_RECORD_ONE_INITIAL_FRAME')
            initial_frames += 1
            continue
        wire = read(out/(stem+'_WIRE.json'))
        raw = wire['text'].encode()
        wrapper = read(out/(stem+'_RESULT.json'))
        ack = dict(sequence=i, bytes=len(raw), sha256=sha256(raw).hexdigest())
        if json.loads(raw) != message or ack != wrapper['transport_ack'] or any(wire[k] != v for k,v in ack.items()):
            raise ValueError('PRIEST_AUDIT_COMPLETE_WIRE')
        proposal = verify_reply(np, json.loads(raw), wrapper, source=source)
        if proposal != read(out/(stem+'_PROPOSAL.json')):
            raise ValueError('PRIEST_AUDIT_PROPOSAL_CHANGED')
        for native in range(k, k+5):
            if native in normal:
                if proposal is None or commands[native, [1,2,5]].tolist() != proposal['raw_request']:
                    raise ValueError('PRIEST_AUDIT_APPLIED_COMMAND')
                covered.add(native)
        processed += 1
    if covered != normal or (fixed_stop and initial_frames != 1):
        raise ValueError('PRIEST_AUDIT_UNCOVERED_APPLIED_COMMAND')
    return dict(query_records=processed, optimizer_calls=processed, NLP_returns=processed,
                initial_frames=initial_frames, actual_normal_ticks=len(covered), optimizer_reexecuted=False,
                verified_origin_refusals=len(refusals))
