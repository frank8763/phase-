"""Proposed use of the existing counted C++ engine with the original checks."""

import math

from experiments.v1907_dwa_reconstruction_contract.escrow import WorkEscrow


LEAD_COUNTS = (0, 5, 10)
STOP_STEPS = 2200
STOP_ROW = [0.0, 0.0, False]
KMAX = 1 / 1.32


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
