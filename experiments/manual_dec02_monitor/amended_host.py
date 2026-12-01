"""Coordinate the isolated observer overlay and original source services on Phase CPU5."""
from pathlib import Path
import os
import subprocess
import sys
import time
from experiments.manual_dec01_memory import night
from experiments.manual_dec02_filters import schedule

ROOT=night.REGISTRY.parent
FILTER_UNIT='phase-dec02-filter-observer.service'


def detached_command(unit):
    args=['systemd-run','--user','--unit='+unit,'--collect','--property=Type=exec','--property=KillMode=mixed',
          '--property=Nice=19','--property=CPUAffinity=5','--property=MemoryMax=8G','--property=MemorySwapMax=0',
          '--property=RuntimeMaxSec='+str(int(night.CLOSE-time.time())),'--property=WorkingDirectory='+str(night.R)]
    env={'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1',
         'NUMEXPR_NUM_THREADS':'1','CUDA_VISIBLE_DEVICES':'','MUJOCO_GL':'osmesa','JAX_ENABLE_X64':'1',
         'JAX_PLATFORMS':'cpu','JAX_ENABLE_COMPILATION_CACHE':'false'}
    return [*args,*['--setenv='+k+'='+v for k,v in env.items()]]


def run():
    night.check_service()
    old=schedule.launch
    def launch(args,label):
        if args[0]=='bwrap':
            args=[*detached_command(FILTER_UNIT),'--wait','--pipe','/usr/bin/aa-exec','-p','chatgpt','--',*args]
        return old(args,label)
    schedule.launch=launch
    schedule.run()


def start():
    end=time.monotonic()+330
    while not (ROOT/'FILTER_OBSERVER_METHOD_VERSIONS.json').is_file():
        if time.monotonic()>=end:raise TimeoutError('Filter freeze pending')
        time.sleep(.4)
    assert (ROOT/'FILTER_HANDOFF_COMPLETE.json').is_file() and not (ROOT/'AMENDED_QUEUE_ONCE.json').exists()
    from experiments.v2334_four_lane_io.entry_support import Group
    Group().close()
    assert subprocess.check_output(['systemctl','--user','show',night.UNIT,'-p','ActiveState','--value'],text=True).strip() in ('inactive','failed')
    subprocess.run(['systemctl','--user','reset-failed',night.UNIT],capture_output=True)
    subprocess.run([*detached_command(night.UNIT),'--no-block',
                    '--property=StandardOutput=append:'+str(ROOT/'AMENDED_QUEUE_CONSOLE.bin'),'--property=StandardError=inherit',
                    '/usr/bin/aa-exec','-p','chatgpt','--',sys.executable,'-B','-m',__spec__.name,'run'],check=True)
    subprocess.run(['systemd-run','--user','--no-block','--collect','--unit=phase-dec02-amended-checkpoint.service',
        '--property=After='+night.UNIT,'--property=BindsTo='+night.UNIT,'--property=CPUAffinity=5',
        '--property=Nice=19','--property=MemoryMax=160M','--property=WorkingDirectory='+str(night.R),
        '--property=RuntimeMaxSec='+str(int(night.CLOSE-time.time())),
        '/usr/bin/aa-exec','-p','chatgpt','--',sys.executable,'-B','-m','experiments.manual_dec02_monitor.checkpoint','watch'],check=True)


if __name__=='__main__':
    if sys.argv[1:]==['start']:start()
    elif sys.argv[1:]==['run']:run()
