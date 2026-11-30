"""Validate saved response equivalence and report original full-case bounds."""

import copy
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'runs/manual_four_lane_production_wire'
ACTUAL = SOURCE/'assignments/PSF/common_01/actual'
DRIVER = ROOT/'experiments/v2271_joined_initializer_recording_driver'
sys.path.insert(0, str(ROOT))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def run():
    from experiments.v2334_four_lane_io.entry_support import receive, verify
    from experiments.manual_four_lane.source_snapshot import load_snapshot
    from experiments.manual_four_lane_batch.paired_prediction import (
        bind_evaluator, compare_saved_branches, prove_pair,
    )
    from experiments.v2271_joined_initializer_recording_driver import metadata_pack
    from experiments.v1903_dwa_durable_proof_pack.proof_pack import read_record

    locks, identity = receive('SCCR')
    def timeout(*_):
        raise TimeoutError('BOUNDED_SAVED_PREDICTION_COMPARISON')
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, 40)
    try:
        core = json.loads((SOURCE/'SOURCE_FREEZE.json').read_bytes())
        snapshot = SOURCE/'FROZEN_SOURCE_INPUTS.json.gz'
        assert sha256(snapshot.read_bytes()).hexdigest() == core['snapshot_sha256']
        sources = load_snapshot(snapshot)['files']
        response_path = DRIVER/'response.py'
        search_path = ROOT/'experiments/v1160_safe_terminal_connection/search.py'
        for path in (response_path, search_path):
            assert sha256(path.read_bytes()).hexdigest() == sources[str(path.relative_to(ROOT))]
        block = {'mujoco', 'torch', 'gymnasium', 'vehicle', 'factory', 'physical', 'rclpy'}
        assert not block.intersection(name.split('.')[0] for name in sys.modules)
        q = load('saved_original_phase_q', search_path)
        assert not block.intersection(name.split('.')[0] for name in sys.modules)
        response = load('saved_original_phase_response', response_path)
        check = bind_evaluator(response_path.read_bytes(), dict(sys=sys),
                               expected_sha=sources[str(response_path.relative_to(ROOT))])
        setup = json.loads((ACTUAL/'physics/SETUP.json').read_bytes())
        task = json.loads((ACTUAL.parent/'PILOT_TASK.json').read_bytes())
        output = []
        native_work = 0
        with (ACTUAL/'DWA_PREDICTIONS.pack').open('rb') as pack:
            for tick in (0, 5, 100, 415, 830):
                verify(locks)
                rows = []
                for label in ('shadow', 'admission_0'):
                    saved = json.loads(metadata_pack.read_bytes(ACTUAL/f'cycle_{tick:06}_{label}.json'))
                    receipt = saved['hybrid_evidence']
                    raw, end = read_record(pack, receipt['offset'], receipt['name'])
                    assert end == receipt['offset'] + receipt['frame_bytes']
                    recipe = json.loads(raw)
                    assert recipe['arrays'] == receipt['arrays_identity']
                    assert recipe['origin_packet'] == saved['origin_packet']
                    rows.append((saved, recipe))
                command = json.loads(metadata_pack.read_bytes(
                    ACTUAL/f'FILTER_QUERY_{tick//5:04}_PROPOSAL.json'))['raw_request']
                parent = rows[0][0]
                common = q, setup, parent['origin_packet']
                steps = 0
                original_predictor = q.model.Predictor
                class Counted(original_predictor):
                    def step(self, *args, **kwargs):
                        nonlocal steps
                        steps += 1
                        return super().step(*args, **kwargs)
                q.model = SimpleNamespace(Predictor=Counted)
                saved_shadow = []
                try:
                    paired = prove_pair(*common, command, task['goal_xy'], parent['causal_source'],
                                        evaluate=check, clone=copy.deepcopy,
                                        persist_shadow=lambda *value:saved_shadow.append(value))
                finally:
                    q.model = SimpleNamespace(Predictor=original_predictor)
                assert len(saved_shadow) == 1 and paired[1] is not None and steps == 4410
                native_work += steps
                branches = []
                for (proof, states, controls, memory), (saved, recipe) in zip(paired, rows, strict=True):
                    assert all(v == saved[k] for k,v in proof.items())
                    r = recipe['requests']
                    requests = q.np.frombuffer(b''.join(bytes.fromhex(x['row_hex'])*x['count']
                                                       for x in r['runs']), dtype='<f8').reshape(r['shape'])
                    arrays = dict(states=states, controls=controls, memory=memory, requests=requests)
                    for name, value in arrays.items():
                        record = recipe['arrays'][name]
                        assert list(value.shape) == record['shape'] and value.dtype.str == record['dtype']
                        assert sha256(value.tobytes()).hexdigest() == record['sha256'], (tick,name)
                    branches.append(arrays)
                output.append(dict(tick=tick, shared_steps=5, evaluated_steps=steps,
                                   comparison=compare_saved_branches(*branches),
                                   saved_gate_values_and_array_bytes_exact=True))
        return dict(scope='SAVED_PSF_PAIRED_ANALYTICAL_PREDICTIONS', cases=output,
                    actual_analytical_steps=native_work, model_or_vehicle_factory_calls=0,
                    actual_vehicle_native=0, numerical_vehicle_replay_native=0,
                    namespace={k:v for k,v in identity.items() if k!='token'},
                    full_production_qualification=False)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        for fd in locks:
            os.close(fd)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))
