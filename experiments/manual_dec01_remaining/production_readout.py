"""Exercise the pending production wiring without reopening a vehicle window."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import numpy as np

from experiments.manual_dec01_remaining import priest_online, verify
from experiments.manual_dec01_remaining.priest_formal_audit import verify_reply
from experiments.manual_dec01_remaining.priest_provider import Priest
from experiments.manual_dec01_remaining.priest_transport import body, projection_input_receipt
from experiments.manual_four_lane.channel import FrameChannel
from experiments.manual_four_lane.method_artifacts import body_binding
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.manual_four_lane_batch.compact_paths import CompactPaths
from experiments.manual_four_lane_batch.native_response import case_work_bound
from experiments.manual_four_lane_batch.production_capacity import (
    GLOBAL_BYTES, SCCR_TASK_BYTES, RemainingProductionBudget, remaining_bound,
)
from experiments.manual_four_lane_batch.runtime import Session
from experiments.v2333_manual_four_cpu.budget import TASK


ROOT = Path(__file__).resolve().parents[2]
FILTERS = ROOT/'runs/manual_dec01_morning_approval_filters'
SCCR = ROOT/'runs/manual_dec01_sccr_frame_quota_qualification'
PRIEST = ROOT/'runs/manual_dec01_priest_causal_online_bootstrap'


def read(path):
    return json.loads(path.read_bytes())


def capacity():
    if os.sched_getaffinity(0) != {2}:
        raise ValueError('SCCR_CAPACITY_CPU2_REQUIRED')
    usage = int(subprocess.check_output(['du', '-sx', '-B1', str(ROOT/'runs')], timeout=25).split()[0])
    certificate = remaining_bound('SCCR')
    sccr = read(SCCR/'ROUND_RESULT.json')
    assert sccr['formal_capacity']['partial_required_bytes'] > TASK
    assert certificate['items']['console_bytes'] == 0
    budget = RemainingProductionBudget(usage, 'SCCR')
    assert budget.admit_lane('SCCR', own_allocated=0, pending_and_held=SCCR_TASK_BYTES) == budget.peak
    try:
        budget.admit_lane('SCCR', own_allocated=0, pending_and_held=SCCR_TASK_BYTES+1)
    except ValueError:
        pass
    else:
        raise AssertionError('SCCR accepted over-cap reservation')
    work = case_work_bound(queries=11520, segment_stops=12, cpp_cap=150_000_000)
    assert work['available'] and 0 < budget.peak < GLOBAL_BYTES
    assert len(body_binding('SCCR','PHREC1_BATCH',True)['bodies']) > 0
    return dict(current_task_limit=TASK, current_depth_plus_physical=sccr['formal_capacity']['partial_required_bytes'],
        candidate_reservation=certificate, group=budget.report(), prediction_work=work,
        actual_phase_runs_allocated_bytes=usage, formal_capacity_qualified=False,
        original_limit_applied=True, new_vehicle_native=0)


def provider_readout(output):
    if os.sched_getaffinity(0) != {3}:
        raise ValueError('PRIEST_PROVIDER_READOUT_CPU3_REQUIRED')
    assert 'class Client:' in body().decode()
    descriptor = body_binding('PRIEST','PHREC1_BATCH',True)
    production_source = load_snapshot(FILTERS/'FROZEN_SOURCE_INPUTS.json.gz')['files']
    message = read(PRIEST/'CAUSAL_REQUEST_WIRE.json')
    actual = PRIEST/'qualification/PRIEST/actual'
    old_reply = read(actual/'ONLINE_REPLY.json')
    saved = [read(actual/f'AUTHOR_WORK_{i:02d}.json') for i in range(1,9)]
    evidence = {name:read(actual/name) for name in ('AUTHOR_RETURN.json', 'PROJECTION_INPUT.json',
        'PROJECTION_ATTEMPT.json', 'PROJECTION_RAW_RETURN.json')}
    evidence['PROJECTION_INPUT.json'] = projection_input_receipt(evidence['PROJECTION_INPUT.json'])
    completed = read(actual/'RESULT.json')
    assert completed['passed'] and completed['optimizer_calls'] == 1 and completed['physical_native'] == 0
    wrapper = dict(passed=True, transport_ack=old_reply['transport_ack'],
        answer=dict(reply=old_reply, evidence=evidence, stages=saved, wall_s=0.))
    expected = verify_reply(np, message, wrapper)
    assert expected is not None
    for edit in ('foreign_ack', 'projection_tampering'):
        altered = deepcopy(wrapper)
        if edit == 'foreign_ack':
            altered['transport_ack']['sha256'] = '0'*64
        else:
            altered['answer']['evidence']['PROJECTION_RAW_RETURN.json']['x_bytes_hex'] = '00'*8
        try:
            verify_reply(np, message, altered)
        except ValueError:
            pass
        else:
            raise AssertionError(edit)

    out = FILTERS/'assignments/PSF/common_03/actual'
    stored = read(out/'RESULT.json')['batch_records']
    native = message['frame']['current']['native']
    with (out/'BATCH_RECORDS.bin').open('rb') as stream:
        access = CompactPaths(out, verify.checked_reader(stream, stored), numpy=np,
            fallback_json=read, fallback_npz=np.load, fallback_sha=lambda p:sha256(p.read_bytes()).hexdigest())
        receipt = access.read_json(out/f'cycle_{native:06d}_origin.json')['receipt']
        record = access.read_json(out/f'SCCR_UNION_{native:06d}.json')
        frame = deepcopy(message['frame'])
        current, req = frame['current'], frame['request']
        del current['shared_information'], req['shared_information_sha256'], current['input_sha256'], req['request_sha256']
        current['input_sha256'] = priest_online.digest(current)
        req['input_sha256'] = current['input_sha256']
        req['request_sha256'] = priest_online.digest(req)

    output.mkdir(exist_ok=False)
    context = SimpleNamespace(BATCH_ACCESS=None, PROGRESS_ACCESS=None, read=read,
        sha=lambda p:sha256(p.read_bytes()).hexdigest())
    session = Session(context, np, SimpleNamespace(output=output), compact_paths=True)
    channel = FrameChannel(maximum_frames=1)

    def save(name, value):
        session.save(name, value, None)

    def client_factory(save, sent):
        assert sent == message
        def read_request():
            with channel.child.makefile('rb') as peer:
                return peer.readline(1024**2+1)

        with ThreadPoolExecutor(max_workers=1) as pool:
            incoming = pool.submit(read_request)
            ack = channel.send(sent)
            wire = incoming.result(timeout=10)
        assert json.loads(wire) == message
        answer = deepcopy(wrapper)
        answer['transport_ack'] = ack
        answer['answer']['reply'] = priest_online.reply(sent, old_reply['projection'], ack=ack)
        channel.acknowledge(ack)
        save('FILTER_QUERY_0000_WIRE.json', dict(text=wire.decode(), **ack))
        save('FILTER_QUERY_0000_RESULT.json', answer)
        return SimpleNamespace(query=lambda:answer['answer'], close=channel.close)

    try:
        provider = Priest(task={'run_id':current['run_id']}, source=production_source, np=np, save=save,
            build_request=lambda *args, **kwargs:frame, client_factory=client_factory,
            port=message['bundle']['author']['port_identity'])
        provider.bind_shared_sensor(lambda receipt:record)
        proposal = provider.propose(receipt, message['selected'], causal=current['causal'], query=0)
        provider.close()
        assert proposal == expected
        save('FILTER_QUERY_0000_PROPOSAL.json', proposal)
        seal = session.seal()
        name = output/'FILTER_QUERY_0000_INPUT.json'
        saved_wire = context.BATCH_ACCESS.read_json(output/'FILTER_QUERY_0000_WIRE.json')['text']
        result = context.BATCH_ACCESS.read_json(output/'FILTER_QUERY_0000_RESULT.json')
        assert context.BATCH_ACCESS.read_json(name) == message
        assert verify_reply(np, json.loads(saved_wire), result) == proposal
        return dict(provider_selected='PRIEST', actual_causal_native=native, saved_proposal=proposal['raw_request'],
            production_derived_modules=len(descriptor['bodies']), independently_rejected_mutations=2,
            exact_batch_roundtrip=seal, reused_prior_actual_solver=True, new_solver_calls=0,
            new_vehicle_native=0, formal_source_qualified=False)
    finally:
        channel.close()
        session.close()


if __name__ == '__main__':
    result = capacity() if sys.argv[1] == 'capacity' else provider_readout(Path(sys.argv[2]).absolute())
    print(json.dumps(result, sort_keys=True))
