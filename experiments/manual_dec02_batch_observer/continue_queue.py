"""Continue unchanged frozen lanes after an independently bounded first task."""
import json
from hashlib import sha256
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from experiments.manual_dec02_batch_repair import supervisor as batch
from experiments.manual_dec02_batch_repair.namespace import command, encoded, save

R, OUT = batch.R, batch.OUT
UNIT = 'phase-dec02-batch.service'


def state(identity):
    if Path('/proc/sys/kernel/random/boot_id').read_text().strip() != identity['boot_id']:
        return 'gone'
    try:
        fields = Path('/proc', str(identity['pid']), 'stat').read_text().rsplit(')', 1)[1].split()
    except FileNotFoundError:
        return 'gone'
    return fields[0] if fields[19] == str(identity['start_ticks']) else 'gone'


def publish_host():
    from experiments.manual_dec01_remaining.recover_publication import publish_fresh
    selected = [Path(__file__).resolve(), Path(__file__).with_name('monitor.py'),
                OUT/'PARALLEL_QUEUE_HANDOFF.json', OUT/'FAIRNESS_HOST_MOUNT_PROBE.json',
                OUT/'FAIRNESS_AUDIT.json']
    names = [str(p.relative_to(R)) for p in selected]
    proof = publish_fresh(root=OUT/'parallel_host_sync', tag='phase-dec02-batch-parallel-host',
        code=names, members=names, summary=dict(
            commit_message='Enable bounded parallel task queues on unchanged frozen sources',
            release_name='Phase repaired batch parallel queue supervisor',
            release_body='Host scheduling and dynamic capacity grouping. Scientific sources, task attempts and existing clocks retain their identities.'))
    save(OUT/'PARALLEL_HOST_REMOTE_CLOSURE.json', encoded(proof))


def replacement_arguments():
    from experiments.manual_dec01_memory import night
    args = ['systemd-run', '--user', '--no-block', '--collect', '--unit='+UNIT,
            '--property=Type=exec', '--property=KillMode=mixed', '--property=TimeoutStopSec=30s',
            '--property=CPUAffinity=5', '--property=Nice=19', '--property=MemoryMax=8G',
            '--property=MemorySwapMax=0', '--property=RuntimeMaxSec='+str(int(night.CLOSE-time.time())),
            '--property=WorkingDirectory='+str(R),
            '--property=StandardOutput=append:'+str(OUT/'PARALLEL_SERVICE_CONSOLE.bin'),
            '--property=StandardError=inherit']
    env = dict(PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
        MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1', CUDA_VISIBLE_DEVICES='', MUJOCO_GL='osmesa',
        JAX_ENABLE_X64='1', JAX_PLATFORMS='cpu', JAX_ENABLE_COMPILATION_CACHE='false')
    args.extend('--setenv='+k+'='+v for k,v in env.items())
    # The systemd manager starts the replacement in the host mount view.
    # Recreate the exact previously verified private source mounts there.
    mounts = ['bwrap', '--bind', '/', '/', '--dev', '/dev']
    for virtual, row in batch.read(OUT/'SOURCE_VIEW.json')['overlay'].items():
        physical = R/row['physical']
        assert sha256(physical.read_bytes()).hexdigest() == row['sha256']
        assert sha256((R/virtual).read_bytes()).hexdigest() == row['sha256']
        mounts.extend(['--ro-bind', str(physical), str(R/virtual)])
    mounts.extend(['--setenv', 'PHASE_DEC02_REPAIR_VIEW', '1', '--chdir', str(R), '--'])
    return [*args, '/usr/bin/aa-exec', '-p', 'chatgpt', '--', *mounts,
            sys.executable, '-B', '-m', __spec__.name, 'queue']


def launch_replacement():
    subprocess.run(replacement_arguments(), check=True, timeout=20)


def handoff():
    from experiments.manual_dec01_memory import night
    from experiments.v2334_four_lane_io.entry_support import Group
    handoff = batch.read(OUT/'PARALLEL_QUEUE_HANDOFF.json')
    parent = handoff['previous_scheduler']
    formal = handoff['untouched_formal_supervisor']
    transferred = False
    try:
        assert state(parent) == 'T'
        while state(formal) not in ('gone', 'Z'):
            if time.time() >= night.CLOSE:
                raise TimeoutError('ORIGINAL_BATCH_CLOSE')
            time.sleep(5)
        Group().close()
        owner = batch.roots()['PSF']/'assignments/PSF'/night.IDS[0]
        assert (owner/'COMPLETION.json').is_file()
        if not (owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
            batch.archive_formal('PSF', night.IDS[0])
        publish_host()
        subprocess.run(['systemctl','--user','stop','phase-dec02-batch-observer.service'], check=True, timeout=20)
        assert state(parent) == 'T' and state(formal) in ('gone', 'Z')
        os.kill(parent['pid'], signal.SIGTERM)
        os.kill(parent['pid'], signal.SIGCONT)
        end = time.monotonic()+30
        while subprocess.check_output(['systemctl','--user','show',UNIT,'-p','ActiveState','--value'],
                                       text=True).strip() in ('active','deactivating'):
            if time.monotonic() > end:
                raise TimeoutError('PREVIOUS_HOST_DID_NOT_EXIT')
            time.sleep(.2)
        Group().close()
        save(OUT/'PARALLEL_QUEUE_HANDOFF_COMPLETE.json', encoded(dict(
            previous_scheduler=parent, original_formal_closed=True, original_formal_archived=True,
            original_numerical_once_retained=True, wall=time.time())))
        launch_replacement()
        transferred = True
        subprocess.run(['systemctl','--user','restart','phase-dec02-batch-observer.service'], check=True, timeout=20)
    finally:
        if not transferred and state(parent) == 'T':
            os.kill(parent['pid'], signal.SIGCONT)


def run_queue():
    from experiments.manual_dec01_memory import night
    from experiments.manual_four_lane.group_owner import identity
    night.check_service()
    night.verify_versions()
    proof = batch.read(OUT/'PARALLEL_HOST_REMOTE_CLOSURE.json')
    assert proof['all_actual_Git_block_member_whole_index_SHA']
    assert (OUT/'PARALLEL_QUEUE_HANDOFF_COMPLETE.json').is_file()
    save(OUT/'PARALLEL_QUEUE_ONCE.json', encoded(dict(identity(os.getpid()), attempts=1,
        registry_sha256=night.sha(night.REGISTRY), cutoff=night.CUTOFF, close=night.CLOSE,
        previous_numerical_once_reopened=False)))
    ready = []
    failed = {}

    def evidence_safe(method):
        for path in (batch.roots()[method]/'assignments'/method).glob('*/AFTERNOON_FORMAL_RESULT.json'):
            result = batch.read(path)
            if (result.get('independent_audit_passed') is not True
                    or result.get('source_unchanged') is not True
                    or result.get('actual_bad_contacts') != 0
                    or result.get('secondary_errors')):
                return False
        return True

    def can_start():
        return time.time() < night.CUTOFF and time.time()+5410 < night.CLOSE

    for method, root in batch.roots().items():
        qualified = root/'NIGHT_QUALIFICATION.json'
        if qualified.is_file():
            if batch.read(qualified)['passed'] and evidence_safe(method):
                ready.append(method)
            else:
                failed[method] = dict(stage='preserved_failed_qualification')
            continue
        if not can_start():
            break
        if not (root/'ACTUAL_INPUT_RECOVERY.json').is_file():
            code = batch.invoke('parallel_publish_'+method, 'publish', [method], method, failed)
            if code:
                failed[method] = dict(stage='source_recovery', returncode=code)
                continue
        code = batch.invoke('parallel_qualify_'+method, 'qualify', [method], method, failed)
        if code:
            failed[method] = dict(stage='qualification', returncode=code)
            batch.invoke('parallel_failure_'+method, 'failure', [method], method, failed)
        else:
            ready.append(method)
        batch.checkpoint('PARALLEL_QUALIFICATION_CLOSED_'+method, failed)

    for task in night.IDS:
        remaining = []
        for method in ready:
            owner = batch.roots()[method]/'assignments'/method/task
            if (owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
                continue
            if (owner/'PILOT_ONCE_CLAIM.json').exists():
                failed[method] = dict(stage='existing_once_barrier', task=task)
                continue
            remaining.append(method)
        while remaining and can_start():
            selected = []
            for method in remaining:
                try:
                    capacity = batch.reserve([*selected, method])
                except ValueError:
                    continue
                selected.append(method)
            if not selected:
                failed['capacity'] = dict(stage='no_original_lane_reservation_fits', task=task)
                break
            stamp = '_'.join(selected)
            save(OUT/(task+'_'+stamp+'_PARALLEL_CAPACITY.json'), encoded(dict(capacity,
                 methods=selected, task=task, unused_slots_only=True)))
            code = batch.invoke('parallel_formal_'+task+'_'+stamp, 'formal', [task,*selected], failures=failed)
            for method in selected:
                owner = batch.roots()[method]/'assignments'/method/task
                if (owner/'COMPLETION.json').is_file():
                    rc = batch.invoke('parallel_archive_'+method+'_'+task, 'archive', [method,task], failures=failed)
                else:
                    rc = code or 1
                if rc or not evidence_safe(method):
                    failed[method] = dict(stage='formal_or_archive', task=task, returncode=rc)
                    ready.remove(method)
                remaining.remove(method)
            batch.checkpoint('PARALLEL_WAVE_CLOSED_'+task, failed)
        if not ready or not can_start():
            break
    report = batch.checkpoint('BATCH_CLOSED', failed)
    save(OUT/'BATCH_COMPLETION.json', encoded(report))


if __name__ == '__main__':
    if sys.argv[1:] == ['handoff']:
        handoff()
    elif sys.argv[1:] == ['queue']:
        run_queue()
    else:
        raise ValueError('Select handoff or queue')
