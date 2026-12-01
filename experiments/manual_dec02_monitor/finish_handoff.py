"""Hand over the running detached queue at a completed independent child boundary."""
import os
from pathlib import Path
import signal
import subprocess
import time
from experiments.manual_dec01_memory import night
from experiments.manual_dec02_monitor.checkpoint import owned
from experiments.manual_four_lane.publish_initializer_inputs import enc,save

root=night.REGISTRY.parent
methodroot=night.R/'runs'/night.ROOTS['PRIEST']
assert (night.R/'runs/manual_dec02_filter_observer/PROSPECTIVE_AMENDMENT.json').is_file()
assert not (root/'FILTER_HANDOFF.json').exists()
claim=root/'QUEUE_CONTINUATION_ONCE.json'
parent=owned(claim)
assert parent['live'] and subprocess.check_output(['systemctl','--user','show',night.UNIT,'-p','MainPID','--value'],text=True).strip()==str(parent['pid'])
# The host waits on detached stage processes. Select an actual child with its own clock and locks.
deadline=time.monotonic()+600
while True:
    found=[]
    for name in ('QUALIFICATION_LAUNCHER_CONSOLE','ONLINE_CONSOLE','CAPACITY_CONSOLE','DEPARTURE_CONSOLE'):
        job=methodroot/(name+'.child.json')
        if job.is_file() and owned(job)['live']:
            found.append((name,job))
    if len(found)==1:break
    if not owned(claim)['live'] or time.monotonic()>=deadline:
        raise ValueError('No active independent PRIEST stage for a safe handover')
    time.sleep(.2)
stage,child=found[0]
handle=os.pidfd_open(parent['pid'])
try:
    assert owned(claim)==parent
    signal.pidfd_send_signal(handle,signal.SIGSTOP)
    try:
        assert owned(child)['live']
        save(root/'FILTER_HANDOFF.json',enc(dict(stage=stage,previous=parent,independent_stage=owned(child),
            scope='Only the outer scheduler paused for the authorized filter observer correction.',wall=time.time())))
        while True:
            p=Path('/proc')/str(owned(child)['pid'])/'stat'
            if not p.exists() or p.read_text().rsplit(')',1)[1].split()[0]=='Z':break
            if time.monotonic()>deadline+5400:raise TimeoutError('Independent original stage did not close')
            time.sleep(.25)
        save(root/'FILTER_HANDOFF_COMPLETE.json',enc(dict(stage=stage,previous=parent,independent_stage_exited=True,wall=time.time())))
        signal.pidfd_send_signal(handle,signal.SIGTERM)
    finally:signal.pidfd_send_signal(handle,signal.SIGCONT)
finally:os.close(handle)
