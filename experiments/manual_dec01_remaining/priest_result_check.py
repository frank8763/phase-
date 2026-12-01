"""Independently check the saved causal peer exchange without another solve."""

import json
from pathlib import Path

import numpy as np

from experiments.manual_dec01_remaining import priest_online
from experiments.manual_four_lane.priest_projection import Problem, digest, first_control
from experiments.v2176_sccr_common_plant_component import geometry
from experiments.v2177_priest_vector_orientation.collocation import arc


def verify(root):
    owner = root/'qualification/PRIEST'
    out = owner/'actual'

    def read(path):
        return json.loads(path.read_bytes())

    frozen = read(root/'PRIEST_SOURCE.json')
    wire = read(root/'CAUSAL_REQUEST_WIRE.json')
    completion = read(owner/'COMPLETION.json')
    result = read(out/'RESULT.json')
    once = read(owner/'ONCE.json')
    from hashlib import sha256
    assert completion['result_sha256'] == sha256((out/'RESULT.json').read_bytes()).hexdigest()
    assert once['attempts'] == 1 and once['source_sha256'] == result['source_sha256']
    assert result['physical_native'] == result['replay_native'] == result['models'] == 0
    if not completion['passed']:
        return dict(real_optimizer_calls=result['optimizer_calls'], physical_native=0,
                    failure=result.get('first_error'), complete_peer_exchange=False)

    answer = read(out/'ONLINE_REPLY.json')
    proposal = priest_online.proposal(wire, answer)
    assert result['optimizer_calls'] == result['projection_calls'] == 1
    assert result['projected'] == answer['projection'] and result['proposed'] == (proposal is not None)
    assert result['author_work']['iterations_completed'] == 12
    assert result['author_work']['inflight_unknown'] is False
    bundle = wire['bundle']
    assert digest(bundle) == frozen['request_bundle_sha256'] and bundle == read(out/'ACTUAL_REQUESTS.json')
    port = bundle['author']['port_identity']
    assert wire == priest_online.request(wire['frame'], wire['selected'], port, frozen['files'], sequence=0)
    author = read(out/'AUTHOR_RETURN.json')['candidate']['reply']
    assert author['input_sha256'] == bundle['author']['input_sha256']
    assert author['origin_native'] == bundle['author']['origin_native']
    assert author['optimizer_accounting']['author_core_source_sha256'] == port['author_sha256']
    raw = read(out/'PROJECTION_RAW_RETURN.json')
    problem = Problem(np, bundle['projection'], author, arc, geometry)
    values = np.frombuffer(bytes.fromhex(raw['x_bytes_hex']), dtype=raw['x_dtype'])
    assert list(values.shape) == raw['x_shape']
    computed = problem.evaluate(values)
    equality = float(abs(computed['equalities']).max())
    minimum = float(computed['minimum_clearance'])
    lower, upper = problem.bounds()
    enabled = bool(raw['success'] and raw['status'] == 0 and equality <= 1e-8
                   and computed['inequalities'].min() >= -1e-8 and minimum >= geometry.REQUIRED
                   and (lower <= values).all() and (values <= upper).all())
    assert enabled == (proposal is not None)
    if enabled:
        assert proposal['raw_request'] == first_control(computed['speeds'], computed['curvatures'], author['gear'])
    return dict(complete_peer_exchange=True, rechecked_request_and_projection=True,
                real_optimizer_calls=1, cem_iterations=12, physical_native=0,
                frozen_causal_native=bundle['author']['origin_native'], proposed=enabled,
                proposal=None if proposal is None else proposal['raw_request'],
                projection_status=raw['status'], projection_message=raw['message'],
                equality_error=equality, sampled_clearance_m=minimum, formal_admitted=False)


if __name__ == '__main__':
    import sys

    print(json.dumps(verify(Path(sys.argv[1]).absolute()), sort_keys=True))
