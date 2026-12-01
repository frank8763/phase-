"""One fresh source-bound fixed-stop qualification under Dec 1 authority."""

import json
import os
from pathlib import Path
import sys
import time

from experiments.manual_four_lane.recording_qualification import change, launch_body
from experiments.manual_four_lane_batch.native_response import SOURCE_ROOT
from experiments.manual_four_lane_batch.production_capacity import REMAINING_METHODS, REMAINING_SOURCES, REPAIRED_ROOT_NAME


R = Path(__file__).resolve().parents[2]
SOURCE_NAMES = {'':'manual_dec01_four_lane','sccr':'manual_dec01_sccr','repaired':'manual_dec01_repaired_four','sensor-owner':'manual_dec01_sensor_owner','online-filters':'manual_dec01_online_filters','unified-filters':'manual_dec01_unified_filters','progress-filters':'manual_dec01_progress_filters'}
SOURCE_NAMES['native-filters'] = SOURCE_ROOT
SOURCE_NAMES['morning-filters'] = 'manual_dec01_morning_filters'
SOURCE_NAMES['morning-approval-filters'] = REPAIRED_ROOT_NAME
SOURCE_NAMES['sccr-frame'] = 'manual_dec01_sccr_frame_qualification'
SOURCE_NAMES['sccr-frame-quota'] = 'manual_dec01_sccr_frame_quota_qualification'
SOURCE_NAMES.update(REMAINING_SOURCES)
selection=os.environ.get('PHASE_BATCH_SOURCE','')
if selection not in SOURCE_NAMES:
    raise ValueError('UNREGISTERED_FRESH_BATCH_SOURCE_SELECTION')
ROOT = R/'runs'/SOURCE_NAMES[selection]
HERE = R/'experiments/manual_four_lane'
REMAINING = REMAINING_METHODS.get(ROOT.name)
CUTOFF = 1796079600
CLOSE = 1796086800
if selection in {'morning-filters','morning-approval-filters','sccr-frame','sccr-frame-quota'} or REMAINING:
    CUTOFF = 1796097600
    CLOSE = 1796104800


from experiments.manual_dec01_memory import night
if ROOT.name in night.BY_ROOT:
    CUTOFF, CLOSE = night.CUTOFF, night.CLOSE


def window(auth):
    if REMAINING is None:
        return CUTOFF, CLOSE
    start, close = auth['new_vehicle_cutoff_unix'], auth['latest_close_unix']
    from experiments.manual_four_lane_batch.production_capacity import GLOBAL_BYTES, task_limit
    if (auth.get('user_explicitly_authorized') is not True or auth.get('one_lane_at_a_time') is not True
            or auth.get('all_six_actual_gates_required') is not True
            or auth.get('methods') != [REMAINING]
            or auth.get('task_cap_bytes') != task_limit(REMAINING) or auth.get('global_cap_bytes') != GLOBAL_BYTES
            or type(start) is not int or type(close) is not int or close <= start
            or ((start,close)!=(night.CUTOFF,night.CLOSE) if ROOT.name in night.BY_ROOT else start<=CUTOFF)):
        raise ValueError('REMAINING_PRODUCTION_FRESH_CAPACITY_AND_WINDOW_REQUIRED')
    return start, close


def launcher():
    start, close = (CUTOFF, CLOSE) if REMAINING is None else window(
        json.loads((ROOT/'AUTHORIZATION.json').read_bytes()))
    raw = launch_body()
    raw = change(raw, b'if now+5410>1796011200:',
                 ('if now>=%d or now+5410>%d:' % (start,close)).encode())
    raw = change(raw, b'if time.time()+5410>1796011200:',
                 ('if time.time()>=%d or time.time()+5410>%d:' % (start,close)).encode())
    if REMAINING is not None:
        from experiments.v2333_manual_four_cpu.budget import LANES
        raw = change(raw,b"METHODS={'PSF':0,'PCBF':1,'SCCR':2}",
                     ('METHODS='+repr({REMAINING:LANES[REMAINING]})).encode())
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
    available = {REMAINING} if REMAINING is not None else {'PSF','PCBF','SCCR'}
    if (os.sched_getaffinity(0)!={5} or not methods
            or len(set(methods))!=len(methods)
            or any(m not in available for m in methods)
            or os.getsid(0)!=os.getpid()):
        raise ValueError('NEW_DISTINCT_QUALIFICATION_SESSION_AND_METHODS_REQUIRED')
    auth = json.loads((ROOT/'AUTHORIZATION.json').read_bytes())
    start, close = window(auth)
    if (auth['new_vehicle_cutoff_unix']!=start or auth['latest_close_unix']!=close
            or auth['new_repaired_source_qualifications_per_method']!=1
            or any(m not in auth['methods'] for m in methods)
            or time.time()>=start or time.time()+5410>close):
        raise ValueError('NEW_AUTHORIZED_QUALIFICATION_DOES_NOT_FIT')
    sys.argv[1:] = ['--source-root',str(ROOT),'--methods',*methods]
    file = str(HERE/'launch_initializer_qualification.py')
    exec(compile(launcher(),file,'exec',dont_inherit=True),
         dict(__file__=file,__name__='__main__'))


if __name__=='__main__':
    main()
