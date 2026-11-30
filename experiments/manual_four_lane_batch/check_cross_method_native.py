"""Compare native response and original Python for distinct real method proposals."""

from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.manual_four_lane_batch.check_prediction_budget import ACTUAL, DRIVER, SOURCE, load
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.manual_four_lane_batch.native_response import case_work_bound, native_rows, prove
from experiments.manual_four_lane_batch.paired_prediction import bind_evaluator
from experiments.v2334_four_lane_io.entry_support import receive, verify


def run():
    locks, identity = receive('SCCR')

    def timeout(*_):
        raise TimeoutError('NATIVE_CROSS_METHOD_SAVED_COMPARISON_TIMEOUT')

    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, 30)
    try:
        def read(path):
            return json.loads(path.read_bytes())

        core = read(SOURCE/'SOURCE_FREEZE.json')
        snapshot = SOURCE/'FROZEN_SOURCE_INPUTS.json.gz'
        assert sha256(snapshot.read_bytes()).hexdigest() == core['snapshot_sha256']
        files = load_snapshot(snapshot)['files']

        def pinned(path):
            assert files[str(path.relative_to(ROOT))] == sha256(path.read_bytes()).hexdigest()
            return path

        search = ROOT/'experiments/v1160_safe_terminal_connection'
        old = read(pinned(search/'SOURCE_FREEZE.json'))
        engine_path = ROOT/'runs/v1159_bounded_steering_load/profile.so'
        sha = sha256(engine_path.read_bytes()).hexdigest()
        assert sha == old['files'][str(engine_path.relative_to(ROOT))]
        parameters = read(pinned(ROOT/'experiments/v1159_bounded_steering_load/PARAMETERS.json'))
        q = load('cross_method_saved_exact_search', pinned(search/'search.py'))
        response_path = pinned(DRIVER/'response.py')
        reference = load('cross_method_exact_reference', response_path)
        evaluate = bind_evaluator(response_path.read_bytes(), dict(sys=sys),
                                  expected_sha=files[str(response_path.relative_to(ROOT))])
        setup = read(ACTUAL/'physics/SETUP.json')
        limits = read(ACTUAL.parent/'LIMITS_DRAFT.json')
        goal = read(ACTUAL.parent/'PILOT_TASK.json')['goal_xy']
        engine = q.accelerator.Engine(setup, parameters['coefficients'])
        peer = ROOT/'runs/manual_online_peer_source/qualification/PCBF/actual'
        frame = ROOT/'runs/manual_pcbf_live186_math_source/qualification/PCBF/actual/ACTUAL_FILTER_INPUT.json'
        raw = read(peer/'RESULT.json')['reply']['answer']['proposal']['raw_request']
        packet = read(frame)['current']['shared_information']['measured_packet']
        priest = read(ROOT/'runs/manual_priest_real_static_cem_source/qualification/PRIEST/actual/RESULT.json')
        if sys.argv[1:] == ['--sccr']:
            lane = ROOT/'runs/v2176_sccr_common_plant_component/components/SCCR/actual'
            setup = read(lane/'physics/SETUP.json')
            engine = q.accelerator.Engine(setup, parameters['coefficients'])
            receipt = read(lane/'SCCR_UNION_000000.json')['receipt']
            proposal = read(lane/'SCCR_CP_000000_PROPOSAL.json')
            assert proposal['origin_native'] == receipt['packet']['native_tick'] == 0
            cases = [('SCCR_SAVED_LEARNED_PROPOSAL', receipt['packet'], proposal['request'])]
        else:
            assert not sys.argv[1:]
            cases = [('PCBF_SAVED_NONZERO_CURVATURE', packet, raw),
                     ('PRIEST_SAVED_PROJECTION_COMMAND', packet, priest['projected']['proposal']['raw_request'])]
        output = []
        for label, origin, command in cases:
            for n in (0,5,10):
                verify(locks)
                requests = [command]*n + [[0.,0.,False]]*2200
                a = reference.prove(q, setup, origin, requests, goal, None)
                b = prove(q, engine, setup, origin, requests, goal, None, evaluate=evaluate)
                output.append(dict(case=label, lead=n, checks_equal=a[0]==b[0],
                                   exact_arrays=[x.tobytes()==y.tobytes() for x,y in zip(a[1:],b[1:],strict=True)],
                                   max_errors=[float(abs(x-y).max()) for x,y in zip(a[1:],b[1:],strict=True)]))
        try:
            native_rows([[.08,0.,False]]*4 + [[0.,0.,False]]*2200)
        except ValueError:
            pass
        else:
            raise AssertionError('INVALID_SHORT_COMMAND_LEAD_ACCEPTED')
        upper = case_work_bound(queries=11520, segment_stops=12, cpp_cap=limits['cpp_native_cap'])
        return dict(scope='NATIVE_RESPONSE_CROSS_METHOD_SAVED_PROPOSALS', cases=output,
                    source_sha256=sha, cpu=identity['actual_cpu'], cpp_work_bound=upper,
                    actual_cpp_analytical_steps=engine.native, original_vehicle_native=0,
                    each_prediction_preserves_full_stop=True, malformed_lead_rejected=True,
                    full_source_ready=False)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        for fd in locks:
            os.close(fd)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))
