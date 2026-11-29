"""Actual readonly PSF client entry, bound before its first output or spawn."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import threading
import types

R = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASE = R / 'experiments/v2271_joined_initializer_recording_driver'


def owner_environment(context):
    from experiments.v2279_joined_independent_auditor_binding.joined import verify_locks
    lease = context.ACTIVE_EXEC_GUARD
    if (os.sched_getaffinity(0) != {2} or lease is None or not lease.active
            or lease.owner != (os.getpid(), threading.get_ident())):
        raise ValueError('V2302_LIVE_CPU2_OWNER_REQUIRED')
    verify_locks(context.GLOBAL_LOCK_FDS)
    if context.remaining(context.read(context.O/'PILOT_WINDOW.json')) <= 1200:
        raise ValueError('V2302_OWNER_WINDOW_EXHAUSTED')
    for p in (HERE / 'peer.py', HERE / 'context.py', BASE / 'native_client.py'):
        lease.pinned(p)
    names = ('PILOT_TASK.json', 'PILOT_ADMISSION.json', 'PILOT_WINDOW.json',
             'PILOT_ONCE_CLAIM.json')
    return dict(os.environ, PHASE_OWNER_PEER_DIGEST=context.digest(
        {name: context.sha(context.O / name) for name in names}))


def command(namespace, output):
    cmd = namespace.command(HERE / 'peer.py', output)
    if '--bind' in cmd or '--unshare-all' not in cmd:
        raise ValueError('V2302_PEER_NAMESPACE_NOT_READONLY')
    index = cmd.index('MUJOCO_GL')
    if cmd[index - 1] != '--setenv' or cmd[index + 1] != 'egl':
        raise ValueError('V2302_ISOLATION_ENVIRONMENT_CHANGED')
    cmd[index + 1] = 'osmesa'
    return cmd


def client_source():
    raw = (BASE / 'native_client.py').read_bytes()
    if hashlib.sha256(raw).hexdigest() != '3edbfb39e3ceec0fd00566f928d8a8c142d26ae314dac45a78162ac7318fd90d':
        raise ValueError('V2302_ORIGINAL_CLIENT_CHANGED')
    from experiments.v2302_integrated_psf_capability.join import replace_once
    text = raw.decode()
    text = replace_once(text, 'from context import R,C,O,read,load,remaining',
                        'from context import R,C,O,read,load,remaining\n'
                        'import context as active_context\n'
                        'from experiments.v2302_integrated_psf_capability import peer')
    text = replace_once(text, ' def __init__(self,save,frame):\n',
                        ' def __init__(self,save,frame):\n'
                        '  bound_environment=peer.owner_environment(active_context)\n')
    text = replace_once(text, 'env=dict(os.environ,PHASE_REPO=',
                        'env=dict(bound_environment,PHASE_REPO=')
    text = replace_once(text, "*ns.command(C/'native_worker.py',self.out)",
                        '*peer.command(ns,self.out)')
    text = replace_once(text, 'channel.FrameChannel(maximum_frames=11520)',
                        'channel.FrameChannel(maximum_frames=100)')
    text = replace_once(text, 'and self.calls<11520,', 'and self.calls<100,')
    return text.encode()


def client_class():
    module = types.ModuleType('V2302_original_bound_client')
    module.__file__ = str(HERE / 'peer.py')
    exec(compile(client_source(), str(HERE / 'peer.py') + ':client', 'exec',
                 dont_inherit=True), vars(module))
    return module.Client


class Client:
    def __new__(cls, save, frame):
        return client_class()(save, frame)


def main():
    # Python selects this directory before any parent numerical import.
    sys.path[:0] = [str(HERE), str(BASE), str(R)]
    import context
    if Path(context.__file__).resolve() != HERE / 'context.py':
        raise ValueError('V2302_CHILD_CONTEXT_NOT_FRESH')
    context.native_authority()  # before NumPy/SciPy or any old worker body
    runpy.run_path(str(BASE / 'native_worker.py'), run_name='__main__')


if __name__ == '__main__':
    main()
