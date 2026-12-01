"""One fresh, detached, no-vehicle online request per approved filter."""

import os
from pathlib import Path
import subprocess
import time

from experiments.manual_four_lane.group_owner import identity, save, quiesce
from experiments.manual_four_lane.publish import sha
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.manual_four_lane_batch.online_frame import read, load_fixed_stop_frame
from experiments.manual_four_lane_batch.qualification import CUTOFF, CLOSE, SOURCE_NAMES
from experiments.manual_four_lane_batch.native_response import SOURCE_ROOT
from experiments.v2302_integrated_psf_capability.assembly import namespace
from experiments.v2334_four_lane_io.entry_support import Group, LANES

R = Path(__file__).resolve().parents[2]
MODE = os.environ.get('PHASE_BATCH_SOURCE') or 'online-filters'
UNIFIED = MODE in {'unified-filters','progress-filters','native-filters','morning-filters','morning-approval-filters'}
ONLINE_ROOTS = {'online-filters':'manual_dec01_online_filters',
                'unified-filters':'manual_dec01_unified_filters',
                'progress-filters':'manual_dec01_progress_filters',
                'native-filters':SOURCE_ROOT,
                'morning-filters':'manual_dec01_morning_filters',
                'morning-approval-filters':SOURCE_NAMES['morning-approval-filters']}
from experiments.manual_dec01_memory import night
if MODE in ('matched-psf','matched-pcbf'):
    UNIFIED=True
    ONLINE_ROOTS[MODE]=night.SOURCES[MODE]
ROOT = R/'runs'/ONLINE_ROOTS[MODE]
METHODS = (night.BY_ROOT[ROOT.name],) if ROOT.name in night.BY_ROOT else ('PSF','PCBF')
ENTRY = R/'experiments/manual_four_lane/online_peer_qualification.py'


def preflight():
    index = ROOT/'FROZEN_SOURCE_INPUTS.json.gz'
    snapshot = load_snapshot(index)
    receipt = read(ROOT/'ACTUAL_INPUT_RECOVERY.json')
    authorization = ROOT/'QUALIFICATION_AUTHORIZATION.json'
    grant = read(authorization)
    if (snapshot['scope'] != ('UNIFIED_BATCH_PRODUCTION_CANDIDATE' if UNIFIED else 'FRESH_BATCH_FILTER_PEER_ONLY')
            or receipt['snapshot_sha256'] != sha(index.read_bytes())
            or receipt['every_actual_remote_block_member_whole_index_SHA'] is not True
            or grant['methods'] != list(METHODS) or grant['maximum_queries_per_lane'] != 1
            or grant['physical_authority'] is not False or grant['new_start_cutoff'] != CUTOFF
            or grant['latest_close'] != CLOSE):
        raise ValueError('EXACT_NEW_DUAL_FILTER_ONLINE_AUTHORITY')
    if time.time() >= CUTOFF or time.time()+185 > CLOSE:
        raise TimeoutError('NEW_FILTER_PEER_WINDOW_CLOSED')
    for member, expected in snapshot['files'].items():
        if sha((R/member).read_bytes()) != expected:
            raise ValueError('ONLINE_OWNER_SOURCE_CHANGED:'+member)
    if any((ROOT/'online_qualification'/method).exists() for method in METHODS):
        raise ValueError('BATCH_FILTER_PEER_ONCE_ALREADY_EXISTS')
    origin = ROOT if UNIFIED else R/grant['fixed_stop_origin_source']
    origin_snapshot = load_snapshot(origin/'FROZEN_SOURCE_INPUTS.json.gz')
    origin_receipt = read(origin/'ACTUAL_INPUT_RECOVERY.json')
    selected = []
    for method in METHODS:
        if UNIFIED and read(origin/'qualification'/method/'COMPLETION.json')['passed'] is not True:
            continue
        load_fixed_stop_frame(origin, method, snapshot=origin_snapshot, recovery=origin_receipt)
        selected.append(method)
    if not selected:
        raise ValueError('NO_PASSED_FIXED_STOP_METHOD')
    return receipt, selected


def launch():
    if os.sched_getaffinity(0) != {5} or os.getsid(0) != os.getpid():
        raise ValueError('DETACHED_CPU5_ONLINE_SUPERVISOR_REQUIRED')
    receipt, selected = preflight()
    group = Group()
    processes = {}
    failure = None
    try:
        for method in selected:
            own = ROOT/'online_qualification'/method
            out = own/'actual'
            out.mkdir(parents=True)
            wall, mono = time.time(), time.monotonic()
            if wall >= CUTOFF or wall+185 > CLOSE:
                raise TimeoutError('FILTER_PEER_WINDOW_CLOSED_BEFORE_ONCE')
            owner = identity(os.getpid())
            window = dict(boot_id=owner['boot_id'], started_unix=wall, started_monotonic=mono,
                          absolute_deadline_unix=wall+180, hard_stop_monotonic=mono+180)
            save(own/'WINDOW.json', window, exclusive=True)
            save(own/'ONCE.json', dict(owner, attempts=1, method=method, created_unix=wall,
                 snapshot_sha256=receipt['snapshot_sha256'], maximum_queries=1,
                 physical_authority=False), exclusive=True)
            endpoint = group.endpoint(method)
            command = ['taskset','-c',str(LANES[method]),'nice','-n','19',
                       *namespace(R, ENTRY, out),method,'--batch']
            env = dict(os.environ, PHASE_BATCH_SOURCE=MODE,
                       PHASE_UNIFIED_PSF_ROOT='batch-'+MODE, PHASE_FILTER_METHOD=method,
                       CUDA_VISIBLE_DEVICES='', MUJOCO_GL='osmesa', OMP_NUM_THREADS='1',
                       OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
                       NUMEXPR_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
            with (own/'OWNER_CONSOLE.bin').open('xb') as log:
                proc = subprocess.Popen(command, cwd=R, env=env, stdin=endpoint,
                                        stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            processes[method] = (proc, own, window)
            save(own/'OWNED_CHILD.json', identity(proc.pid), exclusive=True)
            group.attach(method, proc)
        while any(proc.poll() is None for proc, _, _ in processes.values()):
            for proc, _, window in processes.values():
                if (proc.poll() is None and (time.monotonic() >= window['hard_stop_monotonic']+5
                        or time.time() >= window['absolute_deadline_unix']+5)):
                    quiesce(proc)
            time.sleep(.15)
    except BaseException as error:
        failure = repr(error)
        raise
    finally:
        for proc, _, _ in processes.values():
            if proc.poll() is None:
                quiesce(proc)
        try:
            for method, (proc, own, _) in processes.items():
                result = own/'actual/RESULT.json'
                closed = read(result) if result.is_file() else {}
                save(own/'COMPLETION.json', dict(method=method, closed=True,
                     returncode=proc.returncode, error=failure, identity=read(own/'OWNED_CHILD.json'),
                     passed=bool(proc.returncode==0 and closed.get('passed') is True),
                     result_sha256=sha(result.read_bytes()) if closed else None,
                     new_physical_steps=0, formal_starts=0), exclusive=True)
        finally:
            for sockets in group.pending.values():
                for endpoint in sockets:
                    endpoint.close()
            group.pending.clear()
            group.close()
    return int(any(proc.returncode for proc, _, _ in processes.values()))


if __name__ == '__main__':
    raise SystemExit(launch())
