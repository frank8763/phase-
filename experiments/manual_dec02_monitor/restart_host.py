"""Start one bounded continuation after the previous scheduler and all its children exit."""
import os
import subprocess
import sys
import time
from experiments.manual_dec01_memory import night
from experiments.v2334_four_lane_io.entry_support import Group
root=night.REGISTRY.parent
deadline=time.monotonic()+5450
while not (root/'QUEUE_TRANSFER_COMPLETE.json').is_file():
    if time.monotonic()>deadline:raise TimeoutError('No completed queue transfer')
    time.sleep(.5)
while subprocess.check_output(['systemctl','--user','show',night.UNIT,'-p','ActiveState','--value'],text=True).strip() not in ('inactive','failed'):
    if time.monotonic()>deadline:raise TimeoutError('Old queue owner did not exit')
    time.sleep(.25)
assert not (root/'QUEUE_CONTINUATION_ONCE.json').exists() and time.time()<night.CUTOFF
Group().close()
subprocess.run(['systemctl','--user','reset-failed',night.UNIT],capture_output=True)
args=['systemd-run','--user','--no-block','--unit='+night.UNIT,'--property=Type=exec','--property=KillMode=mixed',
      '--property=CPUAffinity=5','--property=Nice=19','--property=TimeoutStopSec=20s','--property=MemoryMax=8G',
      '--property=MemorySwapMax=0','--property=RuntimeMaxSec='+str(int(night.CLOSE-time.time())),
      '--property=WorkingDirectory='+str(night.R),'--property=StandardOutput=append:'+str(root/'CONTINUATION_CONSOLE.bin'),
      '--property=StandardError=inherit']
env={'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1',
     'NUMEXPR_NUM_THREADS':'1','CUDA_VISIBLE_DEVICES':'','MUJOCO_GL':'osmesa','JAX_ENABLE_X64':'1','JAX_PLATFORMS':'cpu','JAX_ENABLE_COMPILATION_CACHE':'false'}
subprocess.run([*args,*['--setenv='+k+'='+v for k,v in env.items()],'/usr/bin/aa-exec','-p','chatgpt','--',
                sys.executable,'-B','-m','experiments.manual_dec02_monitor.resume_queue'],check=True)
subprocess.run(['systemd-run','--user','--no-block','--unit=phase-dec02-resumed-checkpoint.service',
                '--property=BindsTo='+night.UNIT,'--property=After='+night.UNIT,'--property=CPUAffinity=5',
                '--property=Nice=19','--property=MemoryMax=160M','--property=WorkingDirectory='+str(night.R),
                '--property=RuntimeMaxSec='+str(int(night.CLOSE-time.time())),
                '/usr/bin/aa-exec','-p','chatgpt','--',sys.executable,'-B','-m','experiments.manual_dec02_monitor.checkpoint','watch'],check=True)
