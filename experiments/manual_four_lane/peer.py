"""New filter peer plumbing; uses the live source-bound lane context."""
import os
from pathlib import Path
import time

R = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
LANES = {'PSF': 0, 'PCBF': 1, 'SCCR': 2, 'PRIEST': 3}


def cpu():
    import context
    method = context.METHOD
    if method not in ('PSF', 'PCBF') or os.sched_getaffinity(0) != {LANES[method]}:
        raise ValueError('FILTER_PEER_REAL_LANE_AFFINITY')
    return LANES[method]


def owner_environment(context):
    from experiments.v2334_four_lane_io.entry_support import verify
    cpu()
    guard = context.ACTIVE_EXEC_GUARD
    if guard is None or not guard.active:
        raise ValueError('FILTER_PEER_REQUIRES_ACTIVE_SOURCE_GUARD')
    context.admission(context.read(context.O/'PILOT_TASK.json'))
    verify(context.GLOBAL_LOCK_FDS)
    for p in (Path(__file__).absolute(), HERE/'client_source.py'):
        guard.pinned(p)
    names = ('PILOT_TASK.json', 'PILOT_ADMISSION.json', 'PILOT_WINDOW.json', 'PILOT_ONCE_CLAIM.json')
    return dict(os.environ, PHASE_OWNER_PEER_DIGEST=context.digest(
        {n: context.sha(context.O/n) for n in names}), PHASE_FILTER_METHOD=context.METHOD)


def command(namespace, output):
    # The production namespace adapter supplies a new registered worker entry;
    # an inherited closed worker entry is never silently selected.
    entry = HERE/'worker.py'
    if not entry.is_file():
        raise ValueError('NEW_FILTER_PEER_WORKER_NOT_INTEGRATED')
    cmd = namespace.command(entry, output)
    if '--bind' in cmd or '--unshare-all' not in cmd:
        raise ValueError('FILTER_PEER_NAMESPACE_NOT_READONLY')
    i = cmd.index('MUJOCO_GL')
    assert cmd[i-1] == '--setenv'
    cmd[i+1] = 'osmesa'
    return cmd


def drain(client, deadline):
    """Read every remaining byte from both streams; no discarded tail."""
    while client.sel.get_map():
        if time.monotonic() >= deadline:
            raise TimeoutError('FILTER_CONSOLE_EOF_CLOSE_DEADLINE_UNREAD_UNKNOWN')
        for key, _ in client.sel.select(min(.1, max(0., deadline-time.monotonic()))):
            limit = client.console.next_read_limit
            if not limit:
                raise ValueError('FILTER_CONSOLE_BOUND_BEFORE_DRAIN_READ_UNREAD_UNKNOWN')
            data = os.read(key.fileobj.fileno(), limit)
            if not data:
                client.sel.unregister(key.fileobj)
                continue
            client.console.append(0 if key.fileobj is client.p.stdout else 1, data)
            client.log_bytes += len(data)
            client.log_chunks += 1
            client.log_digest.update(data)
