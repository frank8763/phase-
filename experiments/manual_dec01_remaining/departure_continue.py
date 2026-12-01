"""Continue only the still-unused PRIEST movement and formal scopes after I/O repair."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from experiments.manual_dec01_remaining import afternoon_formal, departure_gate, priest_departure
from experiments.manual_dec01_remaining.afternoon_peer import read, sha
from experiments.manual_dec01_remaining.departure_archive_recovery import recover
from experiments.manual_dec01_remaining.departure_supervisor import (
    APPARMOR_PROFILE, REPO, ROOT, SERVICE, TERMINATION, require_service,
)
from experiments.manual_four_lane.launch_initializer_qualification import identity, save as save_json
from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.v2334_four_lane_io.entry_support import Group


def pending():
    prior = read(ROOT/'PIPELINE_COMPLETION.json')
    ready = read(ROOT/'READY_REMOTE_CLOSURE.json')
    auth = read(ROOT/'AUTHORIZATION.json')
    source = read(ROOT/'ACTUAL_INPUT_RECOVERY.json')
    task = auth['formal_assignments']['PRIEST']
    departure = ROOT/'departure_qualification'/'PRIEST'/priest_departure.QUALIFICATION_TASK
    formal = ROOT/'assignments'/'PRIEST'/task
    if (prior['stage'] != 'READY_ARCHIVE' or prior['formal_once'] is not False
            or set(prior['outcomes']) != {'fixed_stop','online','capacity'}
            or not all(prior['outcomes'].values()) or ready['same_window_part_recovery'] is not True
            or ready['all_actual_Git_block_member_whole_index_SHA'] is not True
            or not (prior['snapshot_sha256']==ready['snapshot_sha256']==source['snapshot_sha256'])
            or (departure/'PILOT_ONCE_CLAIM.json').exists() or (formal/'PILOT_ONCE_CLAIM.json').exists()
            or (ROOT/'DEPARTURE_CONTINUATION_ONCE.json').exists()
            or not time.time() < auth['new_vehicle_cutoff_unix'] or time.time()+5410>=auth['latest_close_unix']):
        raise ValueError('NEW_DEPARTURE_CONTINUATION_REQUIRES_UNUSED_SCOPES_AND_REAL_READY')
    return auth, task, departure, formal, ready


def launch():
    auth, *_ = pending()
    Group().close()
    subprocess.run(['systemctl','--user','reset-failed',SERVICE],check=True,timeout=10)
    argv = ['systemd-run','--user','--no-block','--unit='+SERVICE,'--property=Type=exec',
            '--property=KillMode=mixed','--property=TimeoutStopSec=20s','--property=Nice=19',
            '--property=CPUAffinity=5','--property=WorkingDirectory='+str(REPO),
            '--property=RuntimeMaxSec='+str(int(auth['latest_close_unix']-time.time())),
            '--property=StandardOutput=append:'+str(ROOT/'CONTINUATION_CONSOLE.bin'),
            '--property=StandardError=inherit']
    for name, value in {'PHASE_BATCH_SOURCE':'remaining-priest-departure-straight',
        'PHASE_UNIFIED_PSF_ROOT':'batch-remaining-priest-departure-straight','PYTHONDONTWRITEBYTECODE':'1',
        'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1',
        'CUDA_VISIBLE_DEVICES':'','MUJOCO_GL':'osmesa'}.items():
        argv.append(f'--setenv={name}={value}')
    subprocess.run([*argv,'/usr/bin/aa-exec','-p',APPARMOR_PROFILE,'--',sys.executable,
                    '-B','-m',__spec__.name,'run'],check=True,timeout=15)


def run():
    require_service()
    _, task, departure, formal, ready = pending()
    Group().close()
    signal.pthread_sigmask(signal.SIG_BLOCK,TERMINATION)
    save_json(ROOT/'DEPARTURE_CONTINUATION_ONCE.json',dict(identity(os.getpid()),attempts=1,method='PRIEST',
         snapshot_sha256=ready['snapshot_sha256'],continuation_after='READY_ARCHIVE',ready_release=ready['release_id'],
         formal_task=task,invocation_id=os.environ['INVOCATION_ID'],prior_once_reopened=False))

    def invoke(stage, *args, log_name):
        print(stage,'started',time.time(),flush=True)
        with (ROOT/log_name).open('xb') as stream:
            child=subprocess.Popen([sys.executable,'-B','-m','experiments.manual_dec01_remaining.departure_supervisor',
                'exec','experiments.manual_four_lane.group_owner',*args],cwd=REPO,stdin=subprocess.DEVNULL,
                stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
            save_json(ROOT/(stage+'_SUPERVISOR_CHILD.json'),dict(identity(child.pid),scope=stage))
            while child.poll() is None:
                info=signal.sigtimedwait(TERMINATION,.25)
                if info is not None:
                    save_json(ROOT/'CONTINUATION_TERMINATION_SIGNAL.json',dict(stage=stage,signo=info.si_signo,
                        sender_pid=info.si_pid,sender_uid=info.si_uid,kernel_code=info.si_code,received_unix=time.time()))
                    child.send_signal(signal.SIGTERM)
                    child.wait(timeout=15)
                    raise InterruptedError('PHASE_DEPARTURE_CONTINUATION_SIGTERM')
            stream.flush()
            os.fsync(stream.fileno())
        print(stage,'closed',child.returncode,time.time(),flush=True)
        return child.returncode

    source_helpers = [str(Path(__file__).resolve().relative_to(REPO)),
                      'experiments/manual_dec01_remaining/departure_archive_recovery.py']
    original_publish = departure_gate.publish_fresh

    def publish_support(**kwargs):
        kwargs['code'] = sorted(set(kwargs['code']+source_helpers))
        kwargs['members'] = sorted(set(kwargs['members']+source_helpers))
        return original_publish(**kwargs)

    stage='DEPARTURE'
    outcomes={}
    try:
        code=invoke(stage,'--batch-priest',priest_departure.QUALIFICATION_TASK,
                    '--priest-departure-qualification',log_name='DEPARTURE_CONSOLE.bin')
        if (departure/'COMPLETION.json').is_file():
            stage='DEPARTURE_ARCHIVE'
            departure_gate.publish_fresh=publish_support
            try:
                outcomes['departure']=departure_gate.archive(ROOT)
            except RuntimeError:
                sync=ROOT.with_name(ROOT.name+'_movement_sync')
                report=ROOT/'DEPARTURE_QUALIFICATION_RESULT.json'
                proof=recover(sync)
                save(ROOT/'DEPARTURE_REMOTE_CLOSURE.json',enc(dict(proof,report_sha256=sha(report))))
                outcomes['departure']=read(report)
        if code:
            raise RuntimeError('DEPARTURE_HOST_OR_MOVEMENT_RETURN:'+str(code))
        departure_gate.verify_admission(ROOT,ready['snapshot_sha256'])

        stage='FORMAL'
        code=invoke(stage,'--batch-priest',task,log_name='FORMAL_LAUNCHER_CONSOLE.bin')
        if not (formal/'COMPLETION.json').is_file():
            raise RuntimeError('FORMAL_RETURN_WITHOUT_CLOSURE:'+str(code))
        stage='FORMAL_ARCHIVE'
        try:
            afternoon_formal.close(ROOT,'PRIEST')
        except RuntimeError:
            proof=recover(ROOT.with_name(ROOT.name+'_formal_sync'))
            save(ROOT/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json',enc(proof))
        outcomes['formal_classification']=read(ROOT/'AFTERNOON_FORMAL_RESULT.json')['classification']
    except BaseException as error:
        save_json(ROOT/'DEPARTURE_CONTINUATION_COMPLETION.json',dict(closed=True,passed=False,stage=stage,
            error=repr(error),snapshot_sha256=ready['snapshot_sha256'],outcomes=outcomes,
            formal_once=(formal/'PILOT_ONCE_CLAIM.json').exists()))
        raise
    save_json(ROOT/'DEPARTURE_CONTINUATION_COMPLETION.json',dict(closed=True,passed=True,stage=stage,
        snapshot_sha256=ready['snapshot_sha256'],outcomes=outcomes,formal_once=True))


if __name__=='__main__':
    if sys.argv[1:]==['launch']:
        launch()
    elif sys.argv[1:]==['run']:
        run()
    else:
        raise ValueError('PRIEST_DEPARTURE_CONTINUATION_OPERATION')
