"""One fresh source-bound fixed-stop qualification under Dec 1 authority."""

import json
import os
from pathlib import Path
import sys
import time

from experiments.manual_four_lane.recording_qualification import change, launch_body
from experiments.manual_four_lane_batch.native_response import SOURCE_ROOT
from experiments.manual_four_lane_batch.production_capacity import REPAIRED_ROOT_NAME


R = Path(__file__).resolve().parents[2]
SOURCE_NAMES = {'':'manual_dec01_four_lane','sccr':'manual_dec01_sccr','repaired':'manual_dec01_repaired_four','sensor-owner':'manual_dec01_sensor_owner','online-filters':'manual_dec01_online_filters','unified-filters':'manual_dec01_unified_filters','progress-filters':'manual_dec01_progress_filters'}
SOURCE_NAMES['native-filters'] = SOURCE_ROOT
SOURCE_NAMES['morning-filters'] = 'manual_dec01_morning_filters'
SOURCE_NAMES['morning-approval-filters'] = REPAIRED_ROOT_NAME
SOURCE_NAMES['sccr-frame'] = 'manual_dec01_sccr_frame_qualification'
SOURCE_NAMES['sccr-frame-quota'] = 'manual_dec01_sccr_frame_quota_qualification'
selection=os.environ.get('PHASE_BATCH_SOURCE','')
if selection not in SOURCE_NAMES:
    raise ValueError('UNREGISTERED_FRESH_BATCH_SOURCE_SELECTION')
ROOT = R/'runs'/SOURCE_NAMES[selection]
HERE = R/'experiments/manual_four_lane'
CUTOFF = 1796079600
CLOSE = 1796086800
if selection in {'morning-filters','morning-approval-filters','sccr-frame','sccr-frame-quota'}:
    CUTOFF = 1796097600
    CLOSE = 1796104800


def launcher():
    raw = launch_body()
    raw = change(raw, b'if now+5410>1796011200:',
                 ('if now>=%d or now+5410>%d:' % (CUTOFF,CLOSE)).encode())
    raw = change(raw, b'if time.time()+5410>1796011200:',
                 ('if time.time()>=%d or time.time()+5410>%d:' % (CUTOFF,CLOSE)).encode())
    raw = change(raw,
        b"   group.attach(method,process)\n   logs[method]=(own/'OWNER_CONSOLE.bin').open('xb')\n   sel.register(process.stdout,selectors.EVENT_READ,method)",
        b"   logs[method]=(own/'OWNER_CONSOLE.bin').open('xb')\n   sel.register(process.stdout,selectors.EVENT_READ,method)\n"
        b"   try:group.attach(method,process)\n   except BaseException:\n    stop(process)\n    drain()\n    raise")
    if selection in {'repaired','sensor-owner'}:
        raw = change(raw,b'  for method in order:',b"  from experiments.manual_four_lane_batch.priest_group_lane import launch\n  launch(ROOT,group,children,logs,sel,save,identity)\n  for method in order:")
    compile(raw, str(HERE/'launch_initializer_qualification.py'), 'exec', dont_inherit=True)
    return raw


def main():
    methods = sys.argv[1:]
    if (os.sched_getaffinity(0)!={5} or not methods
            or len(set(methods))!=len(methods)
            or any(m not in {'PSF','PCBF','SCCR'} for m in methods)
            or os.getsid(0)!=os.getpid()):
        raise ValueError('NEW_DISTINCT_QUALIFICATION_SESSION_AND_METHODS_REQUIRED')
    auth = json.loads((ROOT/'AUTHORIZATION.json').read_bytes())
    if (auth['new_vehicle_cutoff_unix']!=CUTOFF or auth['latest_close_unix']!=CLOSE
            or auth['new_repaired_source_qualifications_per_method']!=1
            or any(m not in auth['methods'] for m in methods)
            or time.time()>=CUTOFF or time.time()+5410>CLOSE):
        raise ValueError('NEW_AUTHORIZED_QUALIFICATION_DOES_NOT_FIT')
    sys.argv[1:] = ['--source-root',str(ROOT),'--methods',*methods]
    file = str(HERE/'launch_initializer_qualification.py')
    exec(compile(launcher(),file,'exec',dont_inherit=True),
         dict(__file__=file,__name__='__main__'))


if __name__=='__main__':
    main()
