"""Bind a future sparse PSF/PCBF owner and readonly peer to identical inputs.

This adapter grants no admission. The existing context DENY remains effective.
Old sources, once records, tasks and windows are never edited or relocated.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import runpy
import sys
import types

R = Path(__file__).resolve().parents[1]
BASE = R / 'experiments/v2271_joined_initializer_recording_driver'
ASSEMBLY = R / 'experiments/v2282_sparse_execution_binding/assembly.py'
SELF = R / 'experiments/v2301_filter_process_binding.py'
KEY = 'PHASE_OWNER_PEER_BINDING'
CLIENT_SHA = '3edbfb39e3ceec0fd00566f928d8a8c142d26ae314dac45a78162ac7318fd90d'
FILES = ('PILOT_TASK.json', 'PILOT_ADMISSION.json', 'PILOT_WINDOW.json',
         'PILOT_ONCE_CLAIM.json', 'LIMITS_DRAFT.json')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path):
    path = Path(path).absolute()
    if '..' in path.parts or not path.is_relative_to(R):
        raise ValueError('BINDING_PATH_OUTSIDE_PHASE')
    for part in (path, *path.parents):
        if part == R.parent:
            break
        if part.is_symlink():
            raise ValueError('BINDING_SYMLINK')
    return path


def read(path):
    path = checked(path)
    with path.open('rb') as stream:
        raw = stream.read(1048577)
    if len(raw) > 1048576:
        raise ValueError('BINDING_INPUT_TOO_LARGE')
    return raw


def identity(context):
    """Pure path/code comparison, without reading or admitting a task."""
    source = R / 'runs/v2282_sparse_execution_binding'
    expected = source / 'assignments' / context.METHOD / context.RID
    if (context.R != R or context.C != BASE or context.SOURCE != source
            or context.O != expected or context.METHOD not in ('PSF', 'PCBF')
            or not context.RID or '/' in context.RID or context.RID in ('.', '..')):
        raise ValueError('OWNER_PEER_CONTEXT_MISMATCH')
    paths = (SELF, ASSEMBLY, BASE / 'context.py', BASE / 'native_client.py',
             BASE / 'native_worker.py', BASE / 'native_namespace.py')
    return dict(source=str(checked(source)), output=str(checked(expected)),
                method=context.METHOD, assignment=context.RID,
                code={str(p.relative_to(R)): digest(read(p)) for p in paths})


def snapshot(context):
    value = identity(context)
    raw = {name: read(context.O / name) for name in FILES}
    documents = {name: json.loads(data) for name, data in raw.items()}
    task = documents['PILOT_TASK.json']
    admission = documents['PILOT_ADMISSION.json']
    window = documents['PILOT_WINDOW.json']
    if (task['output'] != str(context.O / 'actual')
            or task['run_root'] != str(context.O)
            or admission['assignment'] != task):
        raise ValueError('OWNER_PEER_TASK_BINDING_MISMATCH')
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    if window['boot_id'] != boot or context.remaining(window) <= 1200:
        raise ValueError('OWNER_PEER_WINDOW_EXPIRED_OR_WRONG_BOOT')
    freeze = read(context.SOURCE / 'SOURCE_FREEZE.json')
    if digest(freeze) != admission['source_freeze_sha256']:
        raise ValueError('OWNER_PEER_SOURCE_FREEZE_MISMATCH')
    value.update(boot_id=boot,
                 files={name: digest(data) for name, data in raw.items()},
                 source_freeze_sha256=digest(freeze))
    return value


def verify_identity(context, expected):
    if identity(context) != expected:
        raise ValueError('OWNER_PEER_CODE_OR_CONTEXT_CHANGED')


def environment(context, existing):
    """Called at the actual owner spawn site, after genuine admission."""
    import threading
    lease = context.ACTIVE_EXEC_GUARD
    if (os.sched_getaffinity(0) != {2} or lease is None or not lease.active
            or lease.owner != (os.getpid(), threading.get_ident())):
        raise ValueError('ADMITTED_CPU2_OWNER_REQUIRED')
    from experiments.v2279_joined_independent_auditor_binding.joined import verify_locks
    verify_locks(context.GLOBAL_LOCK_FDS)
    for path in (SELF, ASSEMBLY, BASE / 'native_client.py', BASE / 'native_worker.py'):
        lease.pinned(path)
    binding = snapshot(context)
    encoded = json.dumps(binding, sort_keys=True, separators=(',', ':'), allow_nan=False)
    if len(encoded) > 16384 or KEY in existing:
        raise ValueError('STALE_OR_OVERSIZED_OWNER_PEER_BINDING')
    return dict(existing, **{KEY: encoded})


def bootstrap_context():
    """Use the SAME explicit sparse assembly in a fresh child interpreter."""
    if 'context' in sys.modules:
        raise ValueError('PEER_REQUIRES_FRESH_INTERPRETER')
    spec = importlib.util.spec_from_file_location('V2301_sparse_assembly', ASSEMBLY)
    assembly = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(assembly)
    return assembly.bind_context()


def peer():
    expected = json.loads(os.environ[KEY])
    context = bootstrap_context()
    if snapshot(context) != expected:
        raise ValueError('OWNER_PEER_IMMUTABLE_INPUT_MISMATCH')
    # No replacement of old DENY. A future source must qualify its real peer.
    context.native_authority()
    runpy.run_path(str(BASE / 'native_worker.py'), run_name='__main__')


def client_source():
    """Derive the actual client with only spawn binding and entry selection."""
    raw = read(BASE / 'native_client.py')
    if digest(raw) != CLIENT_SHA:
        raise ValueError('UNEXPECTED_ORIGINAL_CLIENT_SOURCE')
    text = raw.decode()
    substitutions = (
        ('from context import R,C,O,read,load,remaining',
         'from context import R,C,O,read,load,remaining\n'
         'import context as owner_context\n'
         'from experiments import v2301_filter_process_binding as process_binding'),
        (' def __init__(self,save,frame):\n',
         ' def __init__(self,save,frame):\n'
         '  bound_environment=process_binding.environment(owner_context,os.environ)\n'),
        ('env=dict(os.environ,PHASE_REPO=', 'env=dict(bound_environment,PHASE_REPO='),
        ("  cmd=['taskset','-c','6','nice','-n','19','ionice','-c','3',*ns.command(C/'native_worker.py',self.out)]",
         "  cmd=['taskset','-c','6','nice','-n','19','ionice','-c','3',*process_binding.command(ns,self.out)]"),
    )
    for old, new in substitutions:
        if text.count(old) != 1:
            raise ValueError('CLIENT_CALL_SITE_CHANGED')
        text = text.replace(old, new)
    return text.encode()


def command(namespace, output):
    cmd = namespace.command(SELF, output)
    if '--bind' in cmd:
        raise ValueError('PEER_NAMESPACE_NOT_READONLY')
    indices = [i for i in range(len(cmd)-2)
               if cmd[i:i+3] == ['--setenv', 'MUJOCO_GL', 'egl']]
    if len(indices) != 1:
        raise ValueError('PEER_GL_ENVIRONMENT_CHANGED')
    cmd[indices[0]+2] = 'osmesa'
    return cmd


def client_class():
    # The imported class executes the real changed Popen path; no global
    # sys.modules alias and no monkeypatch of the frozen context is installed.
    module = types.ModuleType('V2301_bound_native_client')
    module.__file__ = str(SELF)
    exec(compile(client_source(), str(SELF) + ':native_client', 'exec'), vars(module))
    return module.Client


def navigation_source():
    """Replace the one real navigation-to-client call, preserving other ASTs."""
    raw = read(BASE / 'navigation.py')
    if digest(raw) != 'd297e126a1b2fccbcb1a4876284363f51d469977be52b51fb3b079fa54d7d725':
        raise ValueError('UNEXPECTED_NAVIGATION_SOURCE')
    old = "load('FILTER_persistent_CPU6_client',C/'native_client.py').Client(save,frame)"
    new = "__import__('experiments.v2301_filter_process_binding',fromlist=['client_class']).client_class()(save,frame)"
    if raw.decode().count(old) != 1:
        raise ValueError('NAVIGATION_CLIENT_CALL_SITE_CHANGED')
    return raw.decode().replace(old, new).encode()


if __name__ == '__main__':
    peer()
