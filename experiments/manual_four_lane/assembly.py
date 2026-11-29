"""Actual provider selection for a new source-bound original vehicle owner.

The production driver calls reserve_before_model before any constructor, then
make_provider after its complete source, capture and shared sensor admission.
This assembly does not replace or manufacture those prerequisites.
"""
import os
from pathlib import Path
import sys
import threading
import types

from experiments.manual_four_lane import providers
from experiments.manual_four_lane.filter_client import ClientFactory, reserve_before_model
from experiments.manual_four_lane.sccr_source import bodies
from experiments.v2333_manual_four_cpu.budget import LANES
from experiments.v2334_four_lane_io.entry_support import verify

HERE = Path(__file__).resolve().parent
R = HERE.parents[1]
FILTER = R/'experiments/v2271_joined_initializer_recording_driver'
SCCR = R/'experiments/v2176_sccr_common_plant_component'


def require_owner(task, source):
    import context
    method = context.METHOD
    if (method not in LANES or os.sched_getaffinity(0) != {LANES[method]}
            or Path(context.__file__).absolute() != HERE/'context.py'):
        raise ValueError('NEW_COMMON_OWNER_CONTEXT_CPU_REQUIRED')
    checked, window, actual_source = context.admission(task)
    if actual_source != source or checked['assignment'] != task:
        raise ValueError('NEW_COMMON_ASSIGNMENT_OR_SOURCE_CHANGED')
    guard = context.ACTIVE_EXEC_GUARD
    if (guard is None or not guard.active or guard.source != source
            or guard.owner != (os.getpid(), threading.get_ident())):
        raise ValueError('NEW_COMMON_ACTIVE_SOURCE_GUARD_REQUIRED')
    verify(context.GLOBAL_LOCK_FDS)
    for p in (Path(__file__).absolute(), HERE/'providers.py', HERE/'navigation.py'):
        guard.pinned(p)
    return context, guard


def register_derived_bodies(guard, method):
    """During guard construction only; producer/origin bytes are also pinned."""
    if guard.active or method not in LANES:
        raise ValueError('REGISTER_NEW_BODIES_BEFORE_GUARD_INSTALL')
    if method in ('PSF', 'PCBF'):
        from experiments.manual_four_lane.client_source import body
        guard.add_body('manual_full_filter_client', body(), str(HERE/'client_source.py')+':client',
                       FILTER/'native_client.py', HERE/'client_source.py')
    elif method == 'SCCR':
        for name, raw in bodies().items():
            guard.add_body('manual_recurrent_'+name, raw, str(SCCR/name),
                           SCCR/name, HERE/'sccr_source.py')
    if method in ('PSF','PCBF','SCCR'):
        from experiments.manual_four_lane.auditor_source import all_bodies
        for path,raw in all_bodies(method).items():
            guard.add_body('manual_scientific_'+path.name,raw,str(path),path,HERE/'auditor_source.py')


def cold_reservations(method, quota):
    if method == 'PRIEST':
        raise ValueError('PRIEST_APPLICABLE_ORIENTATION_SOLVER_NOT_IMPLEMENTED_BEFORE_MODEL')
    if method in ('PSF', 'PCBF'):
        reserve_before_model(quota)
    elif method not in LANES:
        raise ValueError('UNREGISTERED_METHOD')


def make_provider(v, binding, task, source, out, save, quota):
    context, guard = require_owner(task, source)
    method, np = context.METHOD, binding['q'].np
    if method in ('PSF', 'PCBF'):
        for name in ('client_source.py','filter_client.py','peer.py','worker.py','channel.py'):
            guard.pinned(HERE/name)
        build = context.load('manual_fresh_filter_frame', FILTER/'current_request.py').build
        return providers.Filter(method=method, task=task, source=source, np=np, save=save,
                                build_request=build, client_factory=ClientFactory(quota,out))
    if method == 'PRIEST':
        raise ValueError('PRIEST_APPLICABLE_ORIENTATION_SOLVER_NOT_IMPLEMENTED')
    guard.pinned(HERE/'sccr_source.py')
    source_bodies = bodies()
    modules = {}

    def scoped_load(name, path):
        path = Path(path).absolute()
        if path.parent == SCCR and path.name in source_bodies:
            if path.name not in modules:
                raw = source_bodies[path.name]
                guard.pinned(path)
                module = types.ModuleType(name)
                module.__file__ = str(path)
                sys.modules[name] = module
                exec(compile(raw,str(path),'exec',dont_inherit=True),vars(module))
                module.load = scoped_load
                modules[path.name] = module
            return modules[path.name]
        return context.load(name,path)

    controller = context.load('manual_persistent_sccr_controller', SCCR/'cp_controller.py').Controller(task['run_id'])
    try:
        sampler = scoped_load('manual_recurrent_sccr_sampler', SCCR/'union_sampler.py').Sampler(
            v,np,save,quota,source,out,task,binding,controller)
    except BaseException:
        controller.close()
        raise
    return providers.SCCR(task=task,controller=controller,sampler=sampler,save=save,np=np)


def run(v,binding,task,source,out,save,quota,refresh):
    require_owner(task,source)
    from experiments.manual_four_lane.navigation import run as navigate
    provider = make_provider(v,binding,task,source,out,save,quota)
    return navigate(v,binding,task,source,out,save,quota,refresh,provider=provider)
