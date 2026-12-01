"""Bounded prediction-record load using actual saved origins, no vehicle."""
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import types
from hashlib import sha256

R = Path(__file__).resolve().parents[2]
C = R/'experiments/v2271_joined_initializer_recording_driver'
sys.path.insert(0, str(R))

from experiments.manual_four_lane.import_sources import resource_console
from experiments.manual_four_lane.lane_source import derive
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.manual_four_lane_batch.check_saved_batch import CORPUS, load as read_psf
from experiments.manual_four_lane_batch.native_response import SOURCE_ROOT, record_limits
from experiments.manual_four_lane_batch.source import bodies
from experiments.v1436_pathlib_control_rename.bounded_io import OutputBoundary
from experiments.v1903_dwa_durable_proof_pack.proof_pack import read_record
from experiments.v2334_four_lane_io.entry_support import receive, verify


def read(path):
    return json.loads(path.read_bytes())


def fixture(method):
    if method == 'PSF':
        groups, _ = read_psf()
        rows = []
        for query, records in sorted(groups.items()):
            tick = query * 5
            names = [f'cycle_{tick:06d}_{label}.json' for label in ('admission_0', 'shadow')]
            if all(name in records for name in names):
                rows.append((read_request(records, query), *(json.loads(records[n]) for n in names)))
        if len(rows) != 167:
            raise ValueError('ACTUAL_PSF_COMPLETE_SAVED_PAIRS_CHANGED')
        return CORPUS, rows
    historical = R/'runs/manual_dec01_progress_filters'
    path = historical/'online_qualification/PCBF/actual/RESULT.json'
    tracked = subprocess.check_output(['git','show',
        '77c3ec2518511989ed47924837014c6af53569d4:'+str(path.relative_to(R))], cwd=R)
    if tracked != path.read_bytes():
        raise ValueError('ARCHIVED_PCBF_REPLY_CHANGED')
    reply = json.loads(tracked)
    origin = historical/'qualification/PCBF/actual'
    subject = R/'runs/manual_pcbf_live186_math_source/qualification/PCBF/actual/ACTUAL_FILTER_INPUT.json'
    packet = read(subject)['current']['shared_information']['measured_packet']
    return origin, [(reply['reply']['answer']['proposal']['raw_request'],
                     dict(origin_packet=packet, causal_source=None),
                     dict(origin_packet=packet, causal_source=None))]


def read_request(records, query):
    return json.loads(records[f'FILTER_QUERY_{query:04d}_PROPOSAL.json'])['raw_request']


def run(method, output):
    locks, _ = receive(method)

    def timeout(*_):
        raise TimeoutError('PREDICTION_PROOF_LOAD_1800S')
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, 1800)
    try:
        root = R/'runs'/SOURCE_ROOT
        index = root/'FROZEN_SOURCE_INPUTS.json.gz'
        core, recovery = read(root/'SOURCE_FREEZE.json'), read(root/'ACTUAL_INPUT_RECOVERY.json')
        if not (core['native_prediction_evidence'] and recovery['every_actual_remote_block_member_whole_index_SHA']
                and core['snapshot_sha256'] == recovery['snapshot_sha256'] == sha256(index.read_bytes()).hexdigest()):
            raise ValueError('VERIFIED_NATIVE_PRODUCTION_FREEZE_REQUIRED')
        files = load_snapshot(index)['files']
        selected = bodies(method, True)
        descriptors = {r['path']:r for r in json.loads(__import__('gzip').decompress(
            (root/'METHOD_BODY_BINDINGS.json.gz').read_bytes()))[method]['bodies']}

        def load(name, path, *, override=None):
            raw = path.read_bytes()
            key = str(path.relative_to(R))
            if sha256(raw).hexdigest() != files[key]:
                raise ValueError('SOFTWARE_PROBE_INPUT_CHANGED:'+key)
            body = selected.get(path, raw)
            if path in selected and sha256(body).hexdigest() != descriptors[key]['derived_sha256']:
                raise ValueError('PRODUCTION_BODY_CHANGED:'+key)
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            exec(compile(body if override is None else override, str(path), 'exec',
                         dont_inherit=True), vars(module))
            return module

        path = R/'experiments/v1067_causal_replan_brake_reserve/resource_policy.py'
        policy = resource_console(derive(path.read_bytes(),str(path),method)['raw'])
        load('resource_policy',path,override=policy)
        q = load('native_proof_saved_search',R/'experiments/v1160_safe_terminal_connection/search.py')
        class Ledger:
            def __init__(self, limits):
                self.limits = limits
                self.cpp = self.python = 0
                self.inflight = None
                self.poisoned = False
                self.cpp_calls = self.python_calls = 0
                self.cpp_constructions = self.python_constructions = 0

            def before(self, kind, count):
                if self.poisoned or self.inflight is not None:
                    raise ValueError('PROBE_LEDGER_NOT_IDLE')
                cap = self.limits[kind + '_native_cap']
                if type(count) is not int or count <= 0 or getattr(self, kind) + count > cap:
                    raise ValueError('PROBE_LEDGER_CAP')
                self.inflight = (kind, count)

            def done(self, kind, count):
                if self.inflight != (kind, count):
                    raise ValueError('PROBE_LEDGER_COMPLETION')
                setattr(self, kind, getattr(self, kind) + count)
                setattr(self, kind + '_calls', getattr(self, kind + '_calls') + 1)
                self.inflight = None

            def bind(self, q):
                ledger = self
                engine = q.accelerator.Engine
                predictor = q.model.Predictor
                class CountedEngine(engine):
                    def __init__(self, *args, **kwargs):
                        super().__init__(*args, **kwargs)
                        ledger.cpp_constructions += 1
                    def simulate(self, origin, rows):
                        n = sum(int(row[2]) for row in rows)
                        ledger.before('cpp', n)
                        prior = self.native
                        try:
                            result = super().simulate(origin, rows)
                            if self.native - prior != n:
                                raise ValueError('PROBE_CPP_STEP_COUNT')
                            ledger.done('cpp', n)
                            return result
                        except BaseException:
                            ledger.poisoned = True
                            raise
                class CountedPredictor(predictor):
                    def __init__(self, *args, **kwargs):
                        super().__init__(*args, **kwargs)
                        ledger.python_constructions += 1
                    def step(self, *args, **kwargs):
                        ledger.before('python', 1)
                        try:
                            result = super().step(*args, **kwargs)
                            ledger.done('python', 1)
                            return result
                        except BaseException:
                            ledger.poisoned = True
                            raise
                q.accelerator.Engine = CountedEngine
                q.model.Predictor = CountedPredictor

            def snapshot(self):
                return dict(cpp_native=self.cpp, python_native=self.python,
                            cpp_completed_native=self.cpp, python_completed_native=self.python,
                            inflight=self.inflight, cpp_calls=self.cpp_calls,
                            python_calls=self.python_calls,
                            cpp_constructor_returns=self.cpp_constructions,
                            python_constructor_returns=self.python_constructions,
                            poisoned=self.poisoned)
        origin, cases = fixture(method)
        setup = read(origin/'physics/SETUP.json')
        task = read(origin.parent/'PILOT_TASK.json')
        limits = read(root/'qualification'/method/'LIMITS_DRAFT.json')
        ledger = Ledger(limits)
        ledger.bind(q)
        from experiments.v1907_dwa_reconstruction_contract.recipe import digest
        context = types.ModuleType('context')
        context.R,context.C,context.load,context.digest = R,C,load,digest
        sys.modules['context'] = context
        service_class = load('native_proof_production_service',C/'evidence_service.py').Service
        response = load('native_proof_production_response',C/'response.py')

        cap = record_limits()['file_reservation_bytes']
        proof_path = output/'DWA_PREDICTIONS.pack'
        charged, writes = 0, 0

        def charge(path,size):
            nonlocal charged,writes
            if path != proof_path or charged+size>cap:
                raise ValueError('BOUNDED_PREDICTION_PROBE_WRITE')
            charged += size
            writes += 1

        class Quota:
            def __init__(self):
                self.output = output

            def admit(self,pending_bytes,stage):
                if stage != 'BOUNDED_CANONICAL_PROOF_APPEND' or charged+pending_bytes>cap:
                    raise ValueError('BOUNDED_PREDICTION_PROBE_ADMISSION')

        start = time.monotonic()
        available = record_limits()
        proofs = []
        geometry_contexts = {}
        hashes = sha256()
        old_sha_checks = 0
        historical_bit_differences = 0
        historical_max_errors = dict(states=0.0,controls=0.0,memory=0.0,requests=0.0)
        # Each real case's original geometry inputs are used unchanged. The
        # repeated queries exercise load, they do not generate new observations.
        with OutputBoundary(output,charge):
            service = service_class(q,setup=setup,task=task,source=files,out=output,
                                    quota=Quota(),ledger=ledger,window={})
            try:
                items = [(5,'admission_0'),(10,'shadow')]
                branches = [items for _ in range(available['queries'])]
                branches += [[(0,'segment_stop')] for _ in range(available['segment_stops'])]
                branches += [[(0,'goal_stop')]]
                for query,seams in enumerate(branches):
                    if query % 64 == 0: verify(locks)
                    index_case = query % len(cases)
                    command, five, ten = cases[index_case]
                    for lead,label in seams:
                        saved = five if lead != 10 else ten
                        packet, causal = saved['origin_packet'],saved['causal_source']
                        request = [command]*lead + [[0.,0.,False]]*2200
                        from experiments.manual_four_lane_batch.native_response import propagate
                        arrays = propagate(q,service.native.engine,packet,request)
                        context_key = index_case,lead
                        if context_key not in geometry_contexts:
                            reference, *_ = response.evaluate(q,setup,packet,request,task['goal_xy'],causal,
                                arrays['states'],arrays['controls'],arrays['memory'])
                            if lead and method=='PSF':
                                if os.environ.get('PHASE_PREDICTION_DIAGNOSIS') == 'first':
                                    original, *python_arrays = response.prove(
                                        q,setup,packet,request,task['goal_xy'],causal)
                                    return dict(scope='FIRST_SAVED_PSF_PREDICATE_DIAGNOSIS',
                                        actual_cpu=sorted(os.sched_getaffinity(0)),
                                        differences={key:dict(current=value,saved=saved.get(key))
                                                     for key,value in reference.items()
                                                     if value != saved.get(key)},
                                        original_python_differences={key:dict(current=value,saved=saved.get(key))
                                                     for key,value in original.items()
                                                     if value != saved.get(key)},
                                        cpp_equals_python_predicates=original==reference,
                                        cpp_equals_python_arrays=[left.tobytes()==right.tobytes()
                                            for left,right in zip(
                                                (arrays['states'],arrays['controls'],arrays['memory']),
                                                python_arrays,strict=True)],
                                        cpp_arrays_match_saved={key:service.recipe.array_identity(value)
                                            ==saved['hybrid_evidence']['arrays_identity'][key]
                                            for key,value in arrays.items()},
                                        modelwork=ledger.snapshot(),vehicle_steps=0)
                                if not all(value == saved[key] for key,value in reference.items()):
                                    raise ValueError('SAVED_PSF_CHECK_PREDICATE_CHANGED')
                                if {k:service.recipe.array_identity(v) for k,v in arrays.items()} != saved['hybrid_evidence']['arrays_identity']:
                                    if os.environ.get('PHASE_PREDICTION_DIAGNOSIS') == 'arrays':
                                        original,*expected = response.prove(
                                            q,setup,packet,request,task['goal_xy'],causal)
                                        expected=dict(zip(('states','controls','memory'),expected))
                                        expected['requests']=q.np.asarray(request,dtype='<f8')
                                        return dict(scope='FIRST_PSF_SAVED_ARRAY_DIFFERENCE',query=query,
                                            lead=lead,saved_native=saved['native'],
                                            identities={key:dict(native=service.recipe.array_identity(value),
                                                python=service.recipe.array_identity(expected[key]),
                                                saved=saved['hybrid_evidence']['arrays_identity'][key])
                                                for key,value in arrays.items()},
                                            max_errors={key:float(abs(value-expected[key]).max())
                                                for key,value in arrays.items()},
                                            original_checks_equal=original==reference,
                                            vehicle_steps=0,completed_partial_frames=len(proofs))
                                    expected=response.reconstruct(
                                        q,setup,packet,request,task['goal_xy'],causal)
                                    if {key:service.recipe.array_identity(value)
                                        for key,value in expected.items()} != saved['hybrid_evidence']['arrays_identity']:
                                        raise ValueError('ORIGINAL_PYTHON_SAVED_PSF_ARRAY_CHANGED')
                                    errors={key:float(abs(value-expected[key]).max())
                                            for key,value in arrays.items()}
                                    if max(errors.values())>1e-8:
                                        raise ValueError('NATIVE_PSF_ORIGINAL_NUMERICAL_TOLERANCE')
                                    historical_bit_differences += 1
                                    historical_max_errors={key:max(historical_max_errors[key],error)
                                                           for key,error in errors.items()}
                                old_sha_checks += 1
                            geometry_contexts[context_key] = reference
                        proof = dict(geometry_contexts[context_key],
                                     arrays=f'cycle_{query*5:06d}_{label}.npz',executed_native=0)
                        proof['hybrid_evidence'] = service.persist(proof,arrays)
                        proofs.append(proof)
            finally:
                service.close()

            with proof_path.open('rb') as stream:
                for proof in proofs:
                    row = proof['hybrid_evidence']
                    raw,end = read_record(stream,row['offset'],row['name'])
                    if end != row['offset']+row['frame_bytes']:
                        raise ValueError('INDEPENDENT_PROOF_FRAME_LENGTH')
                    hashes.update(sha256(raw).digest())
                    with service.load_full(proof) as reconstructed:
                        if set(reconstructed) != {'requests','controls','states','memory'}:
                            raise ValueError('INDEPENDENT_PROOF_ARRAY_SET')
                if stream.read(1):
                    raise ValueError('PREDICTION_APPEND_TRAILING_BYTES')

        stats = service.snapshot()
        actual = proof_path.stat()
        if (stats['unspent_audit_holds'] or stats['poisoned'] or not stats['live_reconstruction_canary_passed']
                or stats['recipe_records'] != available['recipes'] or stats['full_records'] != 1
                or charged != actual.st_size+8192 or writes != len(proofs)+1):
            raise ValueError('FULL_PREDICTION_PROBE_RECONCILIATION')
        return dict(scope='FULL_REGISTERED_PREDICTION_LOAD_SAVED_ORIGINS',method=method,
                    source_sha256=core['scientific_source_sha256'],queries=available['queries'],
                    unique_recorded_origins=len(cases),original_saved_psf_array_checks=old_sha_checks,
                    historical_cpp_python_bit_different_branches=historical_bit_differences,
                    historical_cpp_python_max_errors=historical_max_errors,
                    original_frame_count=len(proofs),modelwork=ledger.snapshot(),work_and_file_reconciled=True,
                    prediction_bytes=actual.st_size,prediction_allocated_bytes=actual.st_blocks*512,
                    largest_recipe_frame=max(row['hybrid_evidence']['frame_bytes'] for row in proofs[:-1]),
                    goal_frame=proofs[-1]['hybrid_evidence']['frame_bytes'],maximum_reserved_bytes=cap,
                    ordered_independent_recipe_hash=hashes.hexdigest(),elapsed_seconds=time.monotonic()-start,
                    vehicle_steps=0,formal_starts=0,full_vehicle_capacity_qualified=False)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        for fd in locks: os.close(fd)


if __name__ == '__main__':
    method, path = sys.argv[1:]
    output = Path(path).resolve()
    if not output.is_relative_to(R/'runs/manual_dec01_native_capacity_probe') or not output.is_dir():
        raise ValueError('PHASE_PREDICTION_PROBE_OUTPUT')
    print(json.dumps(run(method,output),sort_keys=True),flush=True)
