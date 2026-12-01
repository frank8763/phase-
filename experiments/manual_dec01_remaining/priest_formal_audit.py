"""Verify PRIEST's saved proposals independently of the optimizer process."""

from hashlib import sha256
import json

from experiments.manual_dec01_remaining import priest_online
from experiments.manual_dec01_remaining.priest_transport import projection_input_receipt
from experiments.manual_four_lane.priest_projection import IDENTITY, SIGNED_ORIGIN_IDENTITY, Problem, first_control
from experiments.v1288_baseline_interface.contract import twist
from experiments.v2176_sccr_common_plant_component import geometry
from experiments.v2177_priest_vector_orientation.collocation import arc


def verify_reply(np, message, wrapper, *, source=None):
    value = wrapper['answer']
    answer = value['reply']
    if wrapper['passed'] is not True or wrapper['transport_ack'] != answer['transport_ack']:
        raise ValueError('PRIEST_AUDIT_ACK')
    identity = priest_online.projection_identity(source if source is not None else {})
    low_speed_gate = identity != IDENTITY
    signed_origin = identity == SIGNED_ORIGIN_IDENTITY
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
        command = first_control(check['speeds'], check['curvatures'], author['gear'])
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
    for i, path in enumerate(records.glob('FILTER_QUERY_*_INPUT.json')):
        stem = f'FILTER_QUERY_{i:04d}'
        if path.name != stem+'_INPUT.json':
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
                initial_frames=initial_frames, actual_normal_ticks=len(covered), optimizer_reexecuted=False)
