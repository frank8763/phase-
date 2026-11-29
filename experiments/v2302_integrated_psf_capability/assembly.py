"""Select one integrated driver; original locks, quota and source gates remain."""
import os
from pathlib import Path
import threading
import types

R = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASE = R / 'experiments/v2271_joined_initializer_recording_driver'


def require_driver_entry():
    import context
    from experiments.v2279_joined_independent_auditor_binding.joined import verify_locks
    if Path(context.__file__).resolve() != HERE / 'context.py':
        raise ValueError('V2302_WRONG_DRIVER_CONTEXT')
    lease = context.ACTIVE_EXEC_GUARD
    if (os.sched_getaffinity(0) != {2} or lease is None or not lease.active
            or lease.owner != (os.getpid(), threading.get_ident())):
        raise ValueError('V2302_REAL_ADMITTED_EXEC_LEASE_REQUIRED')
    verify_locks(context.GLOBAL_LOCK_FDS)
    for name in ('assembly.py', 'context.py', 'join.py', 'lifecycle.py', 'peer.py'):
        lease.pinned(HERE / name)


def make_quota(output, limits, source):
    import context
    from experiments.v2285_measured_quota_credit.census import bind
    require_driver_entry()
    inputs = {}
    for name in ('v2283_certificate', 'v2283_eligibility',
                 'v2274_certificate', 'v2274_eligibility'):
        p = context.SOURCE / 'inputs' / name
        context.ACTIVE_EXEC_GUARD.pinned(p)
        inputs[name] = p.read_bytes()
    cls, census = bind(
        output, certificate_raw=inputs['v2283_certificate'],
        eligibility_raw=inputs['v2283_eligibility'],
        prior_certificate_raw=inputs['v2274_certificate'],
        prior_eligibility_raw=inputs['v2274_eligibility'])
    base = cls.prepare_grant.__globals__['base']
    from experiments.v2302_integrated_psf_capability.capacity import bind_quota
    cls = bind_quota(cls)
    alias = types.ModuleType('quota')
    alias.__file__ = str(HERE / 'assembly.py')
    alias.EvidenceQuota, alias.base, alias.census = cls, base, census
    import sys
    if 'quota' in sys.modules:
        raise ValueError('V2302_STALE_QUOTA_ALIAS')
    sys.modules['quota'] = alias
    return cls(output, limits)


def reserve_independent_audit(quota):
    from experiments.v2279_joined_independent_auditor_binding.joined import reserve_cold
    reserve_cold(quota)


def physical_binding(output):
    require_driver_entry()
    from experiments.v2282_sparse_execution_binding.assembly import physical_binding as parent
    # The same source-pinned C2280 complete initializer guard and real known map.
    old, Adapter, _, replay = parent(output)
    import context
    factory = context.load('V2302_snapshot_initializer', HERE/'snapshot.py')
    return old, Adapter, factory, replay


def independent_audit(task, result, source, *, predictive_arrays, quota, save_byte_proof):
    import context
    require_driver_entry()
    from experiments.v2279_joined_independent_auditor_binding.joined import audit
    # context.load selects ONLY the declared derived short-capability scope
    # assertions. The independent complete scientific prefix checks stay intact.
    return audit(task, result, source, predictive_arrays=predictive_arrays,
                 quota=quota, save_byte_proof=save_byte_proof,
                 global_lock_fds=context.GLOBAL_LOCK_FDS)


def namespace(root, entry, output):
    import importlib.util
    spec = importlib.util.spec_from_file_location('V2302_isolate', root/'tools/isolate.py')
    ns = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ns)
    cmd = ns.command(entry, writable=True)
    cmd[cmd.index('--bind')] = '--ro-bind'
    j = cmd.index('--chdir')
    lib = root/'runs/v1063_entry_preparation_20261111/mesa_runtime/usr/lib/x86_64-linux-gnu'
    prefix = '/home/linghu/miniconda3/envs/mk_mujoco/lib'
    ld = ':'.join([str(lib),prefix,prefix+'/python3.10/site-packages/mujoco'])
    cmd[j:j] = ['--bind',str(output),str(output),'--setenv','LD_LIBRARY_PATH',ld]
    cmd[cmd.index('MUJOCO_GL')+1] = 'osmesa'
    return cmd
