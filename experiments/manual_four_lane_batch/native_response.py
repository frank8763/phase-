"""Use the existing counted C++ engine with the original response checks."""

from hashlib import sha256
import json
import math

from experiments.v1907_dwa_reconstruction_contract.escrow import WorkEscrow


LEAD_COUNTS = (0, 5, 10)
STOP_STEPS = 2200
STOP_ROW = [0.0, 0.0, False]
KMAX = 1 / 1.32
SOURCE_ROOT = 'manual_dec01_native_filters'
RECIPE_FRAME_LIMIT = 4608
GOAL_FRAME_LIMIT = 2 * 1024**2


def record_limits():
    queries, segment_stops = 11520, 12
    records = 2*queries + segment_stops
    return dict(queries=queries, segment_stops=segment_stops, recipes=records,
                recipe_frame_bytes=RECIPE_FRAME_LIMIT, goal_frame_bytes=GOAL_FRAME_LIMIT,
                file_reservation_bytes=8192 + records*RECIPE_FRAME_LIMIT + GOAL_FRAME_LIMIT)


def pinned_engine(q, setup, root, files):
    def read(name):
        raw = (root/name).read_bytes()
        if sha256(raw).hexdigest() != files.get(name):
            raise ValueError('NATIVE_ENGINE_SOURCE_CHANGED:' + name)
        return raw

    profile = 'runs/v1159_bounded_steering_load/profile.so'
    original = json.loads(read('experiments/v1160_safe_terminal_connection/SOURCE_FREEZE.json'))
    if sha256(read(profile)).hexdigest() != original['files'][profile]:
        raise ValueError('ORIGINAL_NATIVE_PROFILE_CHANGED')
    config = json.loads(read('experiments/v1159_bounded_steering_load/PARAMETERS.json'))
    return q.accelerator.Engine(setup, config['coefficients'])


class NativeResponse:
    def __init__(self, q, setup, root, files, ledger, response):
        self.engine = pinned_engine(q, setup, root, files)
        self.work = NativeRecipeWork(ledger, queries=11520, segment_stops=12)
        self.evaluate = response.evaluate
        self.reconstruct = response.reconstruct

    def prove(self, q, setup, packet, requests, goal, causal_source):
        return prove(q, self.engine, setup, packet, requests, goal, causal_source,
                     evaluate=self.evaluate)

    def rebuild(self, key, q, packet, requests):
        # NumPy recipes store the original Boolean in a float64 column.
        if requests.ndim != 2 or requests.shape[1] != 3 or not q.np.isin(requests[:,2], [0.,1.]).all():
            raise ValueError('NATIVE_RECIPE_REQUEST_SCHEMA')
        rows = [[v, w, bool(stale)] for v,w,stale in requests.tolist()]
        return self.work.rebuild(key, q, self.engine, packet, rows)


def case_work_bound(*, queries, segment_stops, cpp_cap):
    """Reserve both original predictions and one rebuild of each saved recipe."""
    if (type(queries) is not int or not 0 < queries <= 11520
            or type(segment_stops) is not int or not 0 <= segment_stops <= 12
            or type(cpp_cap) is not int or cpp_cap <= 0):
        raise ValueError('PREDICTION_NATIVE_BOUND_DOMAIN')
    online = queries*(2*STOP_STEPS + 5 + 10) + (segment_stops+1)*STOP_STEPS
    audit = online
    canary = STOP_STEPS+10
    total = online + audit + canary
    return dict(online=online, audit=audit, canary=canary, total=total,
                cpp_cap=cpp_cap, margin=cpp_cap-total, available=total <= cpp_cap)


def native_rows(requests):
    """Validate the frozen request pattern before touching the native engine."""
    lead = len(requests) - STOP_STEPS
    if lead not in LEAD_COUNTS:
        raise ValueError('NATIVE_RESPONSE_STOP_AND_LEAD_LENGTH')
    if any(type(row) is not list or row != STOP_ROW or row[2] is not False
           for row in requests[lead:]):
        raise ValueError('NATIVE_RESPONSE_COMPLETE_ZERO_STOP_REQUIRED')
    if lead == 0:
        return [(0.0, 0.0, STOP_STEPS, 0)]
    all_lead = requests[:lead]
    command = all_lead[0]
    if (type(command) is not list or len(command) != 3
            or any(type(row) is not list or row != command or row[2] is not False
                   for row in all_lead)
            or any(type(x) not in (int, float) or not math.isfinite(x) for x in command[:2])):
        raise ValueError('NATIVE_RESPONSE_UNIFORM_CURRENT_COMMAND_REQUIRED')
    v, w, _ = command
    if abs(v) > .1 or abs(w) > abs(v)*KMAX+1e-12:
        raise ValueError('NATIVE_RESPONSE_COMMAND_DOMAIN')
    steer = math.atan(.6*w/v) if v else 0.0
    return [(steer, float(v), lead, 0), (0.0, 0.0, STOP_STEPS, 0)]


def propagate(q, engine, packet, requests):
    """Preserve all four evidence arrays, with existing Engine work accounting."""
    rows = native_rows(requests)
    origin = dict(q.initial(packet), steering_load_episode=False)
    steps = engine.native
    states, controls, memory = engine.simulate(origin, rows)
    n = len(requests)
    if (engine.native-steps != n or states.shape != (n+1,8)
            or controls.shape != (n,4) or memory.shape != (n+1,5)
            or any(x.dtype.str != '<f8' or not q.np.isfinite(x).all()
                   for x in (states, controls, memory))):
        raise ValueError('NATIVE_RESPONSE_ACCOUNTING_OR_ARRAY_SCHEMA')
    return dict(states=states, controls=controls, memory=memory,
                requests=q.np.asarray(requests, dtype='<f8'))


def prove(q, engine, setup, packet, requests, goal, causal_source, *, evaluate):
    arrays = propagate(q, engine, packet, requests)
    return evaluate(q, setup, packet, requests, goal, causal_source,
                    arrays['states'], arrays['controls'], arrays['memory'])


class NativeRecipeWork:
    """Maintain a separate exact-engine work hold for every audit recipe."""

    def __init__(self, ledger, *, queries, segment_stops):
        cap = ledger.limits['cpp_native_cap']
        bound = case_work_bound(queries=queries, segment_stops=segment_stops, cpp_cap=cap)
        if not bound['available']:
            raise ValueError('NATIVE_RECIPE_WORST_CASE_WORK')
        self.ledger = ledger
        self.escrow = WorkEscrow(cap)
        self.recipe_steps = 0
        self.audit_limit = bound['audit']
        original = ledger.before

        def before(kind, count):
            if kind == 'cpp':
                if self.escrow.active is None:
                    self.escrow.before_online(ledger.cpp, count)
                else:
                    self.escrow.before_rebuild(ledger.cpp, count)
            return original(kind, count)

        ledger.before = before

    def reserve(self, name, requests):
        count = len(requests)
        if count not in {STOP_STEPS+n for n in LEAD_COUNTS} or self.recipe_steps+count > self.audit_limit:
            raise ValueError('NATIVE_RECIPE_REBUILD_BOUND')
        self.escrow.reserve(name, count, self.ledger.cpp)
        self.recipe_steps += count

    def rebuild(self, name, q, engine, packet, requests):
        # The original counted engine must spend the whole reservation.
        self.escrow.begin(name, self.ledger.cpp)
        try:
            arrays = propagate(q, engine, packet, requests)
            self.escrow.finish(self.ledger.cpp)
        except BaseException:
            self.escrow.fail()
            raise
        return arrays
