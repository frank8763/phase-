"""Construct the exact paired predictions with a single shared five-step prefix."""

import ast
import copy
from hashlib import sha256


PREFIX = 5
TAIL = 2200


def response_body(response_source, *, expected_sha):
    """Derive a complete importable module from the checked original loop."""
    if sha256(response_source).hexdigest() != expected_sha:
        raise ValueError('PAIRED_RESPONSE_SOURCE_CHANGED')
    fn, = [node for node in ast.parse(response_source).body
           if isinstance(node, ast.FunctionDef) and node.name == 'prove']
    cutoff, = [i for i, node in enumerate(fn.body)
               if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == '(ss, uu, mm)']
    expected = [
        'np = q.np',
        "kernel = sys.modules['kernel']",
        'origin = dict(q.initial(packet), steering_load_episode=False)',
        'predictor = q.model.Predictor(setup, origin)',
        'ss = [predictor.state.copy()]',
        'uu = []',
        'mm = [np.r_[predictor.adapter.last, predictor.adapter.integral]]',
        ('for vr, wr, stale in requests:\n'
         '    s, u = predictor.step(vr, wr, stale)\n'
         '    ss.append(s.copy())\n'
         '    uu.append(u.copy())\n'
         '    mm.append(np.r_[predictor.adapter.last, predictor.adapter.integral])'),
    ]
    original = ast.Module(body=fn.body[:cutoff], type_ignores=[])
    if ast.dump(original) != ast.dump(ast.parse('\n'.join(expected))):
        raise ValueError('PAIRED_ORIGINAL_STEP_SEAM_CHANGED')
    new = ast.parse('def evaluate(q, setup, packet, requests, goal, causal_source, ss, uu, mm):\n'
                    '    np = q.np\n'
                    "    kernel = sys.modules['kernel']\n")
    new.body[0].body.extend(copy.deepcopy(fn.body[cutoff:]))
    tail = ast.parse(
        'return dict(states=np.asarray(ss), controls=np.asarray(uu), '
        'memory=np.asarray(mm), requests=np.asarray(requests, float))'
    ).body
    reconstruct = copy.deepcopy(fn)
    reconstruct.name = 'reconstruct'
    reconstruct.body = reconstruct.body[:cutoff] + tail
    return response_source + ('\n' + ast.unparse(new.body[0]) +
                              '\n\n' + ast.unparse(reconstruct) + '\n').encode()


def bind_evaluator(response_source, namespace, *, expected_sha):
    scope = dict(namespace)
    exec(compile(response_body(response_source, expected_sha=expected_sha),
                 '<paired-original-response-checks>', 'exec',
                 dont_inherit=True), scope)
    return scope['evaluate']


def _advance(q, predictor, requests, history=None):
    np = q.np
    if history is None:
        states = [predictor.state.copy()]
        controls = []
        memory = [np.r_[predictor.adapter.last, predictor.adapter.integral]]
    else:
        states, controls, memory = map(list, history)
    for v, w, stale in requests:
        x, u = predictor.step(v, w, stale)
        states.append(x.copy())
        controls.append(u.copy())
        memory.append(np.r_[predictor.adapter.last, predictor.adapter.integral])
    return states, controls, memory


def prove_pair(q, setup, packet, command, goal, causal_source, *, evaluate, clone, persist_shadow):
    """Commit the 10+2200 shadow before spending the 5+2200 admission branch.

    The source-specific clone must preserve the complete analytical predictor
    state, including adapter modes and private integrator fields. The caller
    must bind and qualify it for the exact Predictor used by the owner.
    """
    if (type(command) is not list or len(command) != 3 or command[2] is not False
            or not q.np.isfinite(command[:2]).all()):
        raise ValueError('PAIRED_ORIGINAL_COMMAND')
    stop = [[0.0, 0.0, False] for _ in range(TAIL)]
    requests = [command.copy() for _ in range(2*PREFIX)]
    origin = dict(q.initial(packet), steering_load_episode=False)
    admission = q.model.Predictor(setup, origin)
    first = _advance(q, admission, requests[:PREFIX])
    shadow = clone(admission)
    if shadow is admission or shadow.adapter is admission.adapter:
        raise ValueError('PAIRED_PREDICTOR_ALIASED')
    sample = requests + stop
    full = evaluate(q, setup, packet, sample, goal, causal_source,
                    *_advance(q, shadow, sample[PREFIX:], first))
    persist_shadow(*full)
    if not full[0]['passed']:
        return full, None
    sample = requests[:PREFIX] + stop
    candidate = evaluate(q, setup, packet, sample, goal, causal_source,
                         *_advance(q, admission, stop, first))
    return full, candidate


def compare_saved_branches(left, right):
    """Report byte-equal shared prefix and any complete byte-equal aligned tail."""
    if set(left) != set(right) or set(left) != {'states', 'controls', 'memory', 'requests'}:
        raise ValueError('PAIRED_SAVED_ARRAYS')
    prefix_rows = dict(states=PREFIX+1, memory=PREFIX+1, controls=PREFIX, requests=PREFIX)
    equal_prefix = {k: left[k][:n].tobytes() == right[k][:n].tobytes()
                    for k,n in prefix_rows.items()}
    equal_aligned_tail = {k: left[k][-TAIL:].tobytes() == right[k][-TAIL:].tobytes()
                          for k in left}
    return dict(equal_prefix=equal_prefix, equal_aligned_tail=equal_aligned_tail)
