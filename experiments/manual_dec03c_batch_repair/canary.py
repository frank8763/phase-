"""Independent Python/native agreement, with exact native recipe restoration."""
import math


def compare(service, proof, native, python):
    np = service.np
    if set(native) != {'states', 'controls', 'memory', 'requests'} or set(python) != set(native):
        raise ValueError('FRESH_CANARY_ARRAY_FIELDS')
    errors = {}
    for name, actual in native.items():
        expected = python[name]
        if (actual.shape != expected.shape or actual.dtype != expected.dtype
                or not np.isfinite(actual).all() or not np.isfinite(expected).all()):
            raise ValueError('FRESH_CANARY_ARRAY_SCHEMA:' + name)
        errors[name] = float(np.max(np.abs(actual - expected), initial=0.0))
    if errors['requests'] != 0.0 or max(errors.values()) > 1e-8:
        raise ValueError('FRESH_CANARY_ORIGINAL_NUMERICAL_TOLERANCE')
    original, *_ = service.native.evaluate(
        service.q, service.setup, proof['origin_packet'], native['requests'].tolist(),
        service.task_goal, proof['causal_source'],
        python['states'], python['controls'], python['memory'])
    exact = ('passed', 'checks', 'original_whole_checks', 'required_raw_m',
             'origin_packet', 'causal_source', 'native')
    if any(original[name] != proof[name] for name in exact):
        raise ValueError('FRESH_CANARY_ORIGINAL_SAFETY_PREDICATE')
    metrics = ('minimum_raw_m', 'terminal_full_cycle_raw_m', 'original_goal_upper_m')
    if any(not math.isfinite(original[name]) or not math.isfinite(proof[name])
           or abs(original[name] - proof[name]) > 1e-8 for name in metrics):
        raise ValueError('FRESH_CANARY_ORIGINAL_GEOMETRY_METRIC')
    return dict(maximum_errors=errors, all_original_safety_predicates_equal=True,
                recipe_restore_requires_exact_native_bits=True)
