"""One no-plant author PRIEST online exchange on a retained causal frame."""

from hashlib import sha256
import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from experiments.manual_four_lane_batch.priest_moving_qualification import (
    ORIGIN, SCOPE as MOVING_SCOPE, entry_body as moving_body,
)


SCOPE = 'PRIEST_ADAPTED_CAUSAL_ONLINE_WIRE_COMPONENT'


def entry_body():
    raw = moving_body()

    def change(before, after):
        nonlocal raw
        if raw.count(before) != 1:
            raise ValueError('PRIEST_DYNAMIC_SOURCE_SEAM')
        raw = raw.replace(before, after, 1)

    change(('SCOPE = '+repr(MOVING_SCOPE)).encode(), ('SCOPE = '+repr(SCOPE)).encode())
    before = b"        inputs = build(json.loads(pinned(frozen['frame']))"
    start = raw.index(before)
    end = raw.index(b'        if digest(inputs)', start)
    change(raw[start:end],
           b'        from experiments.manual_dec01_remaining import priest_online\n'
           b"        wire = pinned(frozen['wire'])\n"
           b'        message = json.loads(wire)\n'
           b"        identity = {k: port[k] for k in ('author_sha256','ported_sha256')}\n"
           b"        inputs = priest_online.request(message['frame'], message['selected'], identity,\n"
           b"                                       frozen['files'], sequence=0)['bundle']\n"
           b"        if (message['bundle'] != inputs or inputs['causal_swept_disk'] is None\n"
           b"                or priest_online.frame_ack(message)['sha256'] != sha(wire)\n"
           b"                or inputs['current']['fixed_origin_native'] != frozen['first_causal_native']):\n"
           b"            raise ValueError('PRIEST_REGISTERED_CAUSAL_WIRE_CHANGED')\n")
    before = b"        answer = build['run'](inputs['author']"
    start = raw.index(before)
    end = raw.index(b'    except BaseException as error:', start)
    change(raw[start:end],
           b"        projection_authority = dict(scope='FRESH_AUTHOR_PRIEST_ORIENTATION_POSTPROJECTION_ONLY',\n"
           b"            models_authorized=False, actual_remote_source_verified=True, maximum_projection_calls=1,\n"
           b"            implementation_sha256=sha((HERE/'priest_projection.py').read_bytes()),\n"
           b"            input_sha256=digest(inputs['projection']), deadline_unix=authority['absolute_deadline_unix'])\n"
           b"        answer = priest_online.solve(message, expected_sequence=0, source=frozen['files'],\n"
           b"            port=identity, kernel=kernel, jnp=jnp, jax=jax, np=np, minimize=minimize, load=load,\n"
           b"            author=build['run'], budget=budget, author_authority=authority, verify_author=verify_fresh,\n"
           b"            projection_authority=lambda: projection_authority, record=save)\n"
           b"        save('ONLINE_REPLY.json', answer)\n"
           b"        proposal = priest_online.proposal(message, answer)\n"
           b"        result.update(passed=True, proposed=proposal is not None,\n"
           b"            projected=answer['projection'], after_author_resources=report())\n")
    compile(raw, str(ORIGIN), 'exec', dont_inherit=True)
    return raw


def main(source):
    frozen = json.loads((source/'PRIEST_SOURCE.json').read_bytes())
    raw = entry_body()
    if frozen['scope'] != SCOPE or frozen['entry_body_sha256'] != sha256(raw).hexdigest():
        raise ValueError('PRIEST_DYNAMIC_ONLINE_SOURCE_CHANGED')
    exec(compile(raw, str(ORIGIN), 'exec', dont_inherit=True),
         dict(__file__=str(ORIGIN), __name__='__main__'))


def preflight():
    import os
    from experiments.manual_four_lane.native_affinity import install as seal
    from experiments.v2333_manual_four_cpu.resource_policy import install
    from experiments.v2334_four_lane_io.entry_support import receive

    install('PRIEST')
    seal()
    fds, identity = receive('PRIEST')
    try:
        source = entry_body()
        assert all(name not in sys.modules for name in ('jax', 'torch', 'mujoco'))
        print(json.dumps(dict(body_sha256=sha256(source).hexdigest(), cpu=identity['actual_cpu'],
                              locks=len(fds), optimizer_calls=0, physical_steps=0)))
    finally:
        for fd in fds:
            os.close(fd)


if __name__ == '__main__':
    if sys.argv[1:] == ['--preflight']:
        preflight()
    else:
        main(Path(sys.argv[1]).absolute())
