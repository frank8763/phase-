"""Real per-algorithm CPU affinity. Never replace sched_getaffinity.

Use only in a new source-pinned entry, before numerical imports. A thread
created later must inherit the same singleton CPU. No foreign process access.
"""
import os
from pathlib import Path
import subprocess

from experiments.v2333_manual_four_cpu.budget import LANES

_method = None
_pid = None
_setaffinity = os.sched_setaffinity
_setscheduler = os.sched_setscheduler


def _owned(pid):
    if type(pid) is not int or (pid != 0 and
            not (Path('/proc/self/task') / str(pid)).is_dir()):
        raise ValueError('FOREIGN_PROCESS_RESOURCE_MUTATION_REFUSED')


def assigned_cpu():
    if _pid != os.getpid() or _method not in LANES:
        raise ValueError('LANE_POLICY_NOT_INSTALLED_IN_THIS_PROCESS')
    return LANES[_method]


def affinity(pid, mask):
    _owned(pid)
    cpu = assigned_cpu()
    requested = set(mask)
    # The original plant/geometry/peer roles now share this algorithm's core.
    if requested not in ({2}, {4}, {6}, {cpu}):
        raise ValueError('UNREGISTERED_CPU_ROLE')
    return _setaffinity(pid, {cpu})


def scheduler(pid, policy, param):
    _owned(pid)
    assigned_cpu()
    if policy != os.SCHED_IDLE:
        raise ValueError('NONIDLE_PHASE_SCHEDULER_REFUSED')
    return _setscheduler(pid, policy, param)


def install(method):
    global _pid, _method
    if method not in LANES or _pid is not None:
        raise ValueError('EXACTLY_ONE_REGISTERED_LANE_REQUIRED')
    if len(list(Path('/proc/self/task').iterdir())) != 1:
        raise ValueError('INSTALL_BEFORE_STARTING_THREADS')
    cpu = LANES[method]
    affinity_mask = os.sched_getaffinity(0)
    if cpu not in affinity_mask:
        raise ValueError('ASSIGNED_CPU_UNAVAILABLE')
    env = dict(CUDA_VISIBLE_DEVICES='', MUJOCO_GL='osmesa',
               PYOPENGL_PLATFORM='osmesa', LIBGL_ALWAYS_SOFTWARE='1',
               GALLIUM_DRIVER='llvmpipe', LP_NUM_THREADS='1',
               MESA_GLTHREAD='false', OMP_NUM_THREADS='1',
               OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
               NUMEXPR_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    os.environ.update(env)
    # An isolated peer inherits the parent's singleton and affinity seal.
    if affinity_mask != {cpu}:
        _setaffinity(0, {cpu})
    priority = os.getpriority(os.PRIO_PROCESS, 0)
    if priority < 19:
        os.nice(19-priority)
    _setscheduler(0, os.SCHED_IDLE, os.sched_param(0))
    subprocess.run(['ionice', '-c', '3', '-p', str(os.getpid())],
                   check=True, timeout=3, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    _pid, _method = os.getpid(), method
    os.sched_setaffinity = affinity
    os.sched_setscheduler = scheduler
    return report()


def report():
    cpu = assigned_cpu()
    threads = {p.name: sorted(os.sched_getaffinity(int(p.name)))
               for p in Path('/proc/self/task').iterdir()}
    if any(v != [cpu] for v in threads.values()):
        raise ValueError('THREAD_ESCAPED_ITS_ALGORITHM_CPU')
    return dict(method=_method, pid=os.getpid(), assigned_cpu=cpu,
                boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                start_ticks=Path('/proc/self/stat').read_text().split(') ', 1)[1].split()[19],
                actual_thread_affinities=threads,
                nice=os.getpriority(os.PRIO_PROCESS, 0),
                scheduler=os.sched_getscheduler(0),
                actual_affinity_queries_unchanged=True)
