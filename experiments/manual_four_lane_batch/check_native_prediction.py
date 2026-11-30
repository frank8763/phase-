"""Measure the existing native analytical engine against original PSF arrays."""

from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.manual_four_lane_batch.check_prediction_budget import ACTUAL, SOURCE, load
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.v2271_joined_initializer_recording_driver import metadata_pack
from experiments.v2334_four_lane_io.entry_support import receive, verify


def run():
    locks, identity = receive('SCCR')

    def timeout(*_):
        raise TimeoutError('NATIVE_ANALYTICAL_COMPARISON_TIMEOUT')

    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, 45)
    try:
        snapshot = SOURCE/'FROZEN_SOURCE_INPUTS.json.gz'
        core = json.loads((SOURCE/'SOURCE_FREEZE.json').read_bytes())
        assert sha256(snapshot.read_bytes()).hexdigest() == core['snapshot_sha256']
        hashed = load_snapshot(snapshot)['files']

        def pinned(name):
            path = ROOT/name
            assert sha256(path.read_bytes()).hexdigest() == hashed[name], name
            return path

        engine_path = 'experiments/v1159_bounded_steering_load/engine.py'
        parameters = pinned('experiments/v1159_bounded_steering_load/PARAMETERS.json')
        pinned(engine_path)
        source = pinned('experiments/v1160_safe_terminal_connection/search.py')
        freeze = json.loads(pinned('experiments/v1160_safe_terminal_connection/SOURCE_FREEZE.json').read_bytes())
        profile = 'runs/v1159_bounded_steering_load/profile.so'
        profile_sha = sha256((ROOT/profile).read_bytes()).hexdigest()
        assert freeze['files'][profile] == profile_sha
        q = load('saved_native_prediction_reference', source)
        arrays = load('saved_original_rebuild_module',
                      pinned('experiments/v1911_dwa_resource_bootstrap_reconstruction/rebuild.py'))
        response = pinned('experiments/v2271_joined_initializer_recording_driver/response.py')
        original, _ = arrays.bind(response.read_text(), dict(sys=sys))
        setup = json.loads((ACTUAL/'physics/SETUP.json').read_bytes())
        goal = json.loads((ACTUAL.parent/'PILOT_TASK.json').read_bytes())['goal_xy']
        engine = q.accelerator.Engine(setup, json.loads(parameters.read_bytes())['coefficients'])
        rows = []
        for tick in (0, 5, 100, 415, 830):
            verify(locks)
            value = json.loads(metadata_pack.read_bytes(
                ACTUAL/f'FILTER_QUERY_{tick//5:04}_PROPOSAL.json'))
            command = value['raw_request']
            p = json.loads(metadata_pack.read_bytes(ACTUAL/f'cycle_{tick:06d}_origin.json'))['receipt']['packet']
            origin = dict(q.initial(p), steering_load_episode=False)
            for lead in (5, 10):
                commands = [command]*lead + [[0., 0., False]]*2200
                expected = original(q, setup, p, commands, goal, None)
                numeric = engine.simulate(origin, [
                    (*q.accelerator.row(*command[:2])[:2], lead, 0), (0., 0., 2200, 0),
                ])
                proof = json.loads(metadata_pack.read_bytes(
                    ACTUAL/f'cycle_{tick:06d}_{"shadow" if lead == 10 else "admission_0"}.json'))
                errors, exact = {}, {}
                for key, data in zip(('states', 'controls', 'memory'), numeric, strict=True):
                    h = proof['hybrid_evidence']['arrays_identity'][key]['sha256']
                    assert sha256(expected[key].tobytes()).hexdigest() == h
                    assert data.shape == expected[key].shape and q.np.isfinite(data).all()
                    errors[key] = float(abs(data-expected[key]).max())
                    exact[key] = data.tobytes() == expected[key].tobytes()
                rows.append(dict(tick=tick, lead=lead, errors=errors, byte_exact=exact))
        return dict(scope='ORIGINAL_NATIVE_ANALYTICAL_ENGINE_SAVED_CASES',
                    cases=rows, cpp_analytical_native=engine.native,
                    python_reference_native=sum(row['lead']+2200 for row in rows),
                    profile_sha256=profile_sha, old_profile_source_verified=True,
                    all_1e8=all(max(r['errors'].values()) <= 1e-8 for r in rows),
                    all_byte_exact=all(all(r['byte_exact'].values()) for r in rows),
                    actual_vehicle_native=0, numerical_vehicle_replay_native=0,
                    formal_admission=False, cpu=identity['actual_cpu'])
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        for fd in locks:
            os.close(fd)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))
