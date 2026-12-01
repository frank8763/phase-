"""Run one bounded PRIEST qualification and formal assignment in a user service."""

from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


REPO = Path(__file__).resolve().parents[2]
ROOT = REPO/'runs/manual_dec01_priest_departure_straight_production'
SERVICE = 'phase-priest-departure-straight-20261201.service'
APPARMOR_PROFILE = 'chatgpt'
TERMINATION = {signal.SIGTERM}


def require_service(unit=SERVICE):
    cgroup = Path('/proc/self/cgroup').read_text().strip().splitlines()
    if (os.sched_getaffinity(0) != {5} or not os.environ.get('INVOCATION_ID')
            or Path('/proc/self/attr/current').read_text().split()[0] != APPARMOR_PROFILE
            or not any(line.endswith('/'+unit) for line in cgroup)):
        raise ValueError('PHASE_DETACHED_OWNED_CPU5_SERVICE_REQUIRED')


def launch(root):
    auth = json.loads((root/'AUTHORIZATION.json').read_bytes())
    remaining = int(auth['latest_close_unix']-time.time())
    if (root != ROOT or (root/'PIPELINE_ONCE.json').exists()
            or time.time() >= auth['new_vehicle_cutoff_unix'] or remaining < 5410):
        raise ValueError('PHASE_NEW_DEPARTURE_SERVICE_WINDOW_REQUIRED')
    argv = ['systemd-run', '--user', '--no-block', '--unit='+SERVICE,
            '--property=Type=exec', '--property=KillMode=mixed', '--property=TimeoutStopSec=20s',
            '--property=RuntimeMaxSec='+str(remaining), '--property=Nice=19',
            '--property=WorkingDirectory='+str(REPO), '--property=CPUAffinity=5',
            '--property=StandardOutput=append:'+str(root/'SERVICE_CONSOLE.bin'),
            '--property=StandardError=inherit']
    for name, value in {
        'PHASE_BATCH_SOURCE':'remaining-priest-departure-straight',
        'PHASE_UNIFIED_PSF_ROOT':'batch-remaining-priest-departure-straight', 'PYTHONDONTWRITEBYTECODE':'1',
        'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1',
        'CUDA_VISIBLE_DEVICES':'', 'MUJOCO_GL':'osmesa',
    }.items():
        argv.append(f'--setenv={name}={value}')
    subprocess.run([*argv, '/usr/bin/aa-exec', '-p', APPARMOR_PROFILE, '--',
                    sys.executable, '-B', '-m', __spec__.name, 'run'], check=True, timeout=15)


def run():
    from experiments.manual_dec01_remaining import departure_gate, priest_departure
    from experiments.manual_four_lane.group_owner import require_unconsumed_formal
    from experiments.manual_four_lane.launch_initializer_qualification import identity, save
    from experiments.v2334_four_lane_io.entry_support import Group

    require_service()
    root = ROOT
    auth = json.loads((root/'AUTHORIZATION.json').read_bytes())
    cutoff, close = auth['new_vehicle_cutoff_unix'], auth['latest_close_unix']
    index = root/'FROZEN_SOURCE_INPUTS.json.gz'
    snapshot = sha256(index.read_bytes()).hexdigest()
    recovery = json.loads((root/'ACTUAL_INPUT_RECOVERY.json').read_bytes())
    probe = json.loads((root/'PROFILE_ISOLATION_RESULT.json').read_bytes())
    task = auth['formal_assignments']['PRIEST']
    if (auth['scope'] != 'DEC01_PRIEST_DEPARTURE_FRESH_QUALIFICATION'
            or recovery['snapshot_sha256'] != snapshot or not recovery['all_actual_Git_block_member_whole_index_SHA']
            or probe['passed'] is not True or probe['cpu'] != [3] or probe['two_locks'] is not True
            or probe['separate_network_namespace'] is not True or probe['source_mount_read_only'] is not True
            or auth['departure_qualification_task'] != priest_departure.QUALIFICATION_TASK
            or auth['departure_qualification_maximum_queries'] != priest_departure.QUALIFICATION_QUERIES
            or not time.time() < cutoff or time.time()+5410 >= close):
        raise ValueError('PRIEST_DEPARTURE_NEW_FROZEN_RECOVERY_AND_WINDOW_REQUIRED')
    require_unconsumed_formal('PRIEST',task)
    Group().close()
    signal.pthread_sigmask(signal.SIG_BLOCK, TERMINATION)
    save(root/'PIPELINE_ONCE.json',dict(identity(os.getpid()),snapshot_sha256=snapshot,
         attempts=1,method='PRIEST',formal_task=task,source_release_id=recovery['release_id'],
         service=SERVICE,invocation_id=os.environ['INVOCATION_ID'],prior_once_reopened=False))

    def invoke(stage, module, *args, log_name=None):
        print(stage, 'started', time.time(), flush=True)
        with (root/(log_name or stage+'_CONSOLE.bin')).open('xb') as stream:
            child = subprocess.Popen([sys.executable,'-B','-m',__spec__.name,'exec',module,*args],
                cwd=REPO,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
            save(root/(stage+'_SUPERVISOR_CHILD.json'),dict(identity(child.pid),scope=stage))
            while child.poll() is None:
                info = signal.sigtimedwait(TERMINATION, .25)
                if info is not None:
                    save(root/'SERVICE_TERMINATION_SIGNAL.json',dict(
                        stage=stage, signo=info.si_signo, sender_pid=info.si_pid, sender_uid=info.si_uid,
                        kernel_code=info.si_code, received_unix=time.time(), supervisor=identity(os.getpid())))
                    child.send_signal(signal.SIGTERM)
                    child.wait(timeout=15)
                    raise InterruptedError('PHASE_DETACHED_SERVICE_SIGTERM')
            stream.flush()
            os.fsync(stream.fileno())
        print(stage, 'closed', child.returncode, time.time(), flush=True)
        return child.returncode

    def require_success(code, label):
        if code:
            raise RuntimeError(f'{label} returned {code}')

    tools = 'experiments.manual_dec01_remaining.'
    owner_module = 'experiments.manual_four_lane.group_owner'
    actual = root/'assignments/PRIEST'/task
    phase = 'FIXED_STOP'
    outcomes = {}
    try:
        code = invoke(phase,'experiments.manual_four_lane_batch.qualification','PRIEST',
                      log_name='QUALIFICATION_LAUNCHER_CONSOLE.bin')
        if (root/'qualification/PRIEST/actual/RESULT.json').is_file():
            require_success(invoke('FIXED_STOP_ARCHIVE',tools+'afternoon_stop',str(root),'PRIEST'),'FIXED_STOP_ARCHIVE')
        require_success(code,phase)
        outcomes['fixed_stop'] = json.loads((root/'ROUND_RESULT.json').read_bytes())['passed']
        if outcomes['fixed_stop'] is not True:
            raise ValueError('PHASE_FIXED_STOP_GATE_FAILED')
        for phase, module, args in (
            ('ONLINE', 'afternoon_peer', ('owner',)),
            ('CAPACITY', 'afternoon_capacity', ('owner',)),
            ('READY_ARCHIVE', 'afternoon_ready', ()),
        ):
            code = invoke(phase,tools+module,*args,str(root),'PRIEST')
            if (code and phase=='READY_ARCHIVE'
                    and (root.with_name(root.name+'_ready_sync')/'RELEASE_RESPONSE.json').is_file()
                    and not (root/'READY_REMOTE_CLOSURE.json').exists()):
                from experiments.manual_dec01_remaining.departure_archive_recovery import ready
                ready(root)
            else:
                require_success(code,phase)
            outcomes[phase.lower()] = True

        phase = 'DEPARTURE'
        dep = root/'departure_qualification/PRIEST'/priest_departure.QUALIFICATION_TASK
        code = invoke(phase,owner_module,'--batch-priest',priest_departure.QUALIFICATION_TASK,
                      '--priest-departure-qualification')
        if (dep/'COMPLETION.json').is_file():
            outcomes['departure'] = departure_gate.archive(root)
        require_success(code,phase)
        departure_gate.verify_admission(root,snapshot)

        phase = 'FORMAL'
        code = invoke(phase,owner_module,'--batch-priest',task,log_name='FORMAL_LAUNCHER_CONSOLE.bin')
        phase = 'FORMAL_ARCHIVE'
        if (actual/'COMPLETION.json').is_file():
            archived = invoke(phase,tools+'afternoon_formal',str(root),'PRIEST')
            if (archived and (root.with_name(root.name+'_formal_sync')/'RELEASE_RESPONSE.json').is_file()
                    and not (root/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').exists()):
                from experiments.manual_dec01_remaining.departure_archive_recovery import recover
                from experiments.manual_four_lane.publish_initializer_inputs import enc,save as save_bytes
                proof = recover(root.with_name(root.name+'_formal_sync'))
                save_bytes(root/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json',enc(proof))
            else:
                require_success(archived,phase)
            outcomes['formal_classification'] = json.loads((root/'AFTERNOON_FORMAL_RESULT.json').read_bytes())['classification']
        elif code:
            require_success(code,'FORMAL_WITHOUT_COMPLETION')
        if 'formal_classification' not in outcomes:
            raise ValueError('FORMAL_ARCHIVE_REQUIRED')
    except BaseException as error:
        save(root/'PIPELINE_COMPLETION.json',dict(closed=True,passed=False,stage=phase,error=repr(error),
             snapshot_sha256=snapshot,outcomes=outcomes,formal_once=(actual/'PILOT_ONCE_CLAIM.json').exists()))
        raise
    save(root/'PIPELINE_COMPLETION.json',dict(closed=True,passed=True,stage=phase,
         snapshot_sha256=snapshot,outcomes=outcomes,formal_once=True))


if __name__ == '__main__':
    if sys.argv[1] == 'exec':
        signal.pthread_sigmask(signal.SIG_UNBLOCK, TERMINATION)
        os.execv(sys.executable,[sys.executable,'-B','-m',*sys.argv[2:]])
    elif sys.argv[1:] == ['launch']:
        launch(ROOT)
    elif sys.argv[1:] == ['run']:
        run()
    else:
        raise ValueError('PRIEST_DEPARTURE_SERVICE_OPERATION')
