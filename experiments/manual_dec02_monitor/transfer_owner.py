"""Transfer the host queue while the independently supervised PCBF fixed stop completes."""
import os
from pathlib import Path
import signal
import subprocess
import time

from experiments.manual_dec01_memory import night
from experiments.manual_dec02_monitor.checkpoint import owned
from experiments.manual_four_lane.publish_initializer_inputs import enc,save

ROOT=night.REGISTRY.parent
PCBF=night.R/'runs'/night.ROOTS['PCBF']


def run():
    assert os.sched_getaffinity(0)=={5}
    assert not (ROOT/'QUEUE_TRANSFER.json').exists()
    assert night.read(night.R/'runs'/night.ROOTS['PRIEST']/'ACTUAL_INPUT_RECOVERY.json')['all_actual_Git_block_member_whole_index_SHA']
    psf=night.R/'runs'/night.ROOTS['PSF']
    console=psf/'online_qualification/PSF/OWNER_CONSOLE.bin'
    assert b"NameError: name 'batch' is not defined" in console.read_bytes()
    since=time.monotonic()
    path=PCBF/'QUALIFICATION_LAUNCHER_CONSOLE.child.json'
    worker=PCBF/'qualification/PCBF/OWNED_CHILD.json'
    while not (path.exists() and worker.exists()):
        if time.monotonic()-since>240 or (PCBF/'NIGHT_QUALIFICATION.json').exists():
            raise ValueError('PCBF did not reach an independently supervised fixed-stop window')
        time.sleep(.25)
    job=owned(path)
    head=owned(ROOT/'PIPELINE_ONCE.json')
    assert job['live'] and head['live'] and owned(worker)['live']
    assert subprocess.check_output(['systemctl','--user','show',night.UNIT,'-p','MainPID','--value'],text=True).strip()==str(head['pid'])
    pidfd=os.pidfd_open(head['pid'])
    paused=False
    try:
        assert owned(ROOT/'PIPELINE_ONCE.json')==head
        signal.pidfd_send_signal(pidfd,signal.SIGSTOP)
        paused=True
        # Only the scheduler is stopped. Both the actual worker and its
        # independent launcher retain their original deadlines and locks.
        save(ROOT/'QUEUE_TRANSFER.json',enc(dict(previous=head,independent_launcher=job,untouched_worker=owned(worker),
            reason='Recovered PRIEST source and shared filter receipt defect; continue all unused stages exactly once.',
            wall=time.time(),old_formal_starts=0)))
        while not (worker.parent/'COMPLETION.json').is_file() or owned(worker)['live']:
            if time.monotonic()-since>5430:
                raise TimeoutError('PCBF independent supervisor did not close')
            time.sleep(.5)
        while True:
            proc=Path('/proc')/str(job['pid'])/'stat'
            if not proc.exists() or proc.read_text().rsplit(')',1)[1].split()[0]=='Z':
                break
            if time.monotonic()-since>5440:raise TimeoutError('Launcher still closing')
            time.sleep(.2)
        assert not (PCBF/'online_qualification/PCBF/ONCE.json').exists()
        save(ROOT/'QUEUE_TRANSFER_COMPLETE.json',enc(dict(previous=head,launcher=job,
            fixed_closure_sha256=night.sha(worker.parent/'COMPLETION.json'),worker_exited=True,original_once_preserved=True)))
        signal.pidfd_send_signal(pidfd,signal.SIGTERM)
        signal.pidfd_send_signal(pidfd,signal.SIGCONT)
        paused=False
    finally:
        if paused:
            signal.pidfd_send_signal(pidfd,signal.SIGCONT)
        os.close(pidfd)


if __name__=='__main__':run()
