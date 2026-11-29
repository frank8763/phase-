"""Bounded concurrent original owners, one real CPU per registered method.

This is an actual launcher, not a source-qualification generator. Each method
must independently present its real source/gates/recovery before its once is
claimed. A missing method cannot prevent other genuinely ready methods from
running. All four full224MiB slices remain reserved, including skipped lanes.
No retry, old source window, scheduler automation or substitute PRIEST exists.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import time
from experiments.manual_four_lane.owner_budget import CONSOLE_CAP

R=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
LANES={'PSF':0,'PCBF':1,'SCCR':2,'PRIEST':3}
SOURCE=R/'runs/manual_four_lane_production'
NEW_VEHICLE_CUTOFF=1795993200.0
OVERALL_CUTOFF=1796000400.0


def identity(pid):
    return dict(pid=pid,start_ticks=Path('/proc',str(pid),'stat').read_text().split(') ',1)[1].split()[19],
        boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())


def save(path,value,*,exclusive=False):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    if len(raw)>65536:raise ValueError('OWNER_METADATA64KIB')
    with Path(path).open('xb'if exclusive else'wb')as f:
        if f.write(raw)!=len(raw):raise OSError('OWNER_SHORT_WRITE')
        f.flush();os.fsync(f.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def context(method,task_id):
    os.environ.update(PHASE_FILTER_METHOD=method,PHASE_TASK_ID=task_id,PHASE_REPO=str(R))
    name='manual_group_preflight_'+method
    spec=importlib.util.spec_from_file_location(name,HERE/'context.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def preflight(method,task_id):
    if method=='PRIEST':
        raise ValueError('NO_APPLICABLE_AUTHOR_PRIEST_PROVIDER_NO_SUBSTITUTE')
    c=context(method,task_id);core,q,receipt=c.source_prerequisites()
    task=c.frozen(c.O/'PILOT_TASK.json',core['files']);c.registered_task(task)
    c.frozen(c.O/'LIMITS_DRAFT.json',core['files'])
    for name in ('PILOT_ONCE_CLAIM.json','OWNED_CHILD.json','COMPLETION.json'):
        if(c.O/name).exists():raise ValueError('NO_RETRY_EXISTING_OWNER:'+name)
    if(c.O/'actual').exists()and any((c.O/'actual').iterdir()):
        raise ValueError('NO_REUSE_NONEMPTY_ACTUAL_OUTPUT')
    for n,h in core['files'].items():
        if c.sha(R/n)!=h:raise ValueError('FRESH_SOURCE_CHANGED:'+n)
    from experiments.manual_four_lane.method_artifacts import body_binding
    if c.frozen(c.METHOD_SOURCE/'MANUAL_BODY_BINDING.json',core['files'])!=body_binding(method):
        raise ValueError('METHOD_DERIVED_BODY_DESCRIPTOR_CHANGED')
    capacity=c.frozen(SOURCE/'GROUP_RESERVATION.json',core['files'])
    from experiments.v2333_manual_four_cpu.budget import GroupBudget
    budget=GroupBudget(capacity['charged_before_group'])
    if (capacity.get('actual_original702_and5linktext_verified')is not True
            or capacity.get('cpu_by_method')!=LANES
            or capacity.get('boot_id')!=identity(os.getpid())['boot_id']):
        raise ValueError('FRESH_FOUR_LANE_CAPACITY_PROOF_REQUIRED')
    return c,core,q,receipt,task,budget


def quiesce(process):
    for sig in (signal.SIGINT,signal.SIGTERM,signal.SIGKILL):
        if process.poll()is not None:return
        try:os.killpg(process.pid,sig)
        except ProcessLookupError:return
        try:process.wait(timeout=5)
        except subprocess.TimeoutExpired:continue
    process.wait(timeout=5)


def run(task_id):
    if os.sched_getaffinity(0)!={5}:raise ValueError('GROUP_OWNER_CPU5_ONLY')
    now=time.time()
    if now>=NEW_VEHICLE_CUTOFF:raise ValueError('NO_NEW_VEHICLES_AFTER_MONDAY07')
    def stop_signal(signum,frame):
        raise KeyboardInterrupt('GROUP_OWNER_SIGNAL:'+str(signum))
    signal.signal(signal.SIGTERM,stop_signal)
    ready={};refused={}
    for method in LANES:
        try:ready[method]=preflight(method,task_id)
        except Exception as e:refused[method]=repr(e)
    if not ready:
        # No source, once, directory, model or lock is created for this refusal.
        print(json.dumps(dict(scope='OVERNIGHT_GROUP_NO_READY_METHOD',refused=refused,
            algorithm_starts=0,formal48=0,source_or_runtime_once_claims=0)),flush=True)
        return 2
    from experiments.v2334_four_lane_io.entry_support import Group
    from experiments.v2302_integrated_psf_capability.assembly import namespace
    group=Group();children={};streams={};failure=None
    selector=selectors.DefaultSelector()
    try:
        budget=next(iter(ready.values()))[-1]
        if any(v[-1]!=budget for v in ready.values()):raise ValueError('GROUP_CAPACITY_PROOFS_DIFFER')
        for method,(c,core,q,receipt,task,_)in ready.items():
            now=time.time();mono=time.monotonic()
            if now>=NEW_VEHICLE_CUTOFF:raise ValueError('ADMISSION_CUTOFF_DURING_GROUP_START')
            hard=min(now+5400,OVERALL_CUTOFF)
            if hard-now<5400:raise ValueError('FULL_ORIGINAL5400S_ROUND_NO_LONGER_FITS')
            out=c.O/'actual';out.mkdir(exist_ok=True)
            window=dict(started_unix=now,started_monotonic=mono,normal_end_unix=now+4200,
                absolute_deadline_unix=hard,hard_stop_monotonic=mono+(hard-now),
                boot_id=identity(os.getpid())['boot_id'])
            claim=dict(**identity(os.getpid()),created_unix=now,attempts=1,method=method,
                task_id=task_id,source_freeze_sha256=c.sha(SOURCE/'SOURCE_FREEZE.json'))
            save(c.O/'PILOT_ONCE_CLAIM.json',claim,exclusive=True)
            save(c.O/'PILOT_WINDOW.json',window,exclusive=True)
            save(c.O/'PILOT_ADMISSION.json',dict(scope='MANUAL_FOUR_LANE_SCIENTIFIC_RUN',
                models_authorized=True,runtime_exec_binding_admitted=True,assignment=task,
                source_freeze_sha256=claim['source_freeze_sha256'],
                qualification_sha256=c.sha(c.METHOD_SOURCE/'SOURCE_QUALIFICATION.json'),
                ready_receipt_sha256=c.sha(c.METHOD_SOURCE/'REMOTE_READY_RECEIPT.json')),exclusive=True)
            save(c.O/'APPROVAL.json',dict(models_authorized=True,
                absolute_deadline_unix=hard,allowed_task_ids=[task_id]),exclusive=True)
            endpoint=group.endpoint(method)
            cmd=['taskset','-c',str(LANES[method]),'nice','-n','19',
                 *namespace(R,HERE/'entry.py',out)]
            env=dict(os.environ,PHASE_FILTER_METHOD=method,PHASE_TASK_ID=task_id,
                PHASE_REPO=str(R),CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',
                OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
            process=subprocess.Popen(cmd,cwd=R,env=env,stdin=endpoint,
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
            children[method]=dict(process=process,context=c,window=window,bytes=0,
                source=core['files'],identity=identity(process.pid),console_cap_exceeded=False)
            save(c.O/'OWNED_CHILD.json',children[method]['identity'],exclusive=True)
            group.attach(method,process)
            log=(c.O/'OWNER_CONSOLE.bin').open('xb');streams[method]=log
            selector.register(process.stdout,selectors.EVENT_READ,method)
        # A namespace child returning from source admission and lock handoff is
        # still not reported as an algorithm start. Only actual driver records
        # determine model/native/replay/arrival counts.
        while selector.get_map():
            for method,row in children.items():
                if time.monotonic()>row['window']['hard_stop_monotonic']+5 and row['process'].poll()is None:
                    row['hard_deadline_termination']=True;quiesce(row['process'])
            for key,_ in selector.select(.25):
                method=key.data;row=children[method]
                remaining=CONSOLE_CAP-row['bytes']
                if remaining<=0:
                    row['console_cap_exceeded']=True;quiesce(row['process'])
                    selector.unregister(key.fileobj);continue
                b=os.read(key.fileobj.fileno(),min(16384,remaining))
                if not b:selector.unregister(key.fileobj);continue
                if streams[method].write(b)!=len(b):raise OSError('OWNER_CONSOLE_SHORT_WRITE')
                row['bytes']+=len(b)
        for row in children.values():row['process'].wait(timeout=5)
    except BaseException as e:
        failure=repr(e)
        for row in children.values():quiesce(row['process'])
        raise
    finally:
        selector.close()
        for log in streams.values():log.flush();os.fsync(log.fileno());log.close()
        try:
            for method,row in children.items():
                c=row['context'];process=row['process'];path=c.O/'actual/RESULT.json'
                result=c.read(path)if path.is_file()else None
                save(c.O/'COMPLETION.json',dict(closed=True,returncode=process.returncode,
                    host_error=failure,method=method,task_id=task_id,owner_identity=row['identity'],
                    console_bytes=row['bytes'],console_cap_exceeded=row['console_cap_exceeded'],
                    hard_deadline_termination=row.get('hard_deadline_termination',False),
                    source_unchanged=all(c.sha(R/n)==h for n,h in row['source'].items()),
                    result_sha256=c.sha(path)if result else None,
                    passed=bool(not failure and process.returncode==0 and result and result.get('passed')),
                    actual_native=result.get('new_actual_native')if result else None,
                    replay_native=result.get('own_replay_native')if result else None,
                    whole_navigation_passed=result.get('whole_navigation_passed')if result else None,
                    remote_barrier_closed=False,formal_completion_not_claimed=True))
        finally:
            for parent,child in group.pending.values():parent.close();child.close()
            group.pending.clear()
            for row in children.values():
                if row['process'].poll()is None:quiesce(row['process'])
            group.close()
    print(json.dumps(dict(scope='OVERNIGHT_ORIGINAL_OWNER_GROUP_CLOSED',
        launched_owners=list(children),refused_before_launch=refused,
        formal_completion_not_claimed=True,remote_barrier_closed=False)),flush=True)
    return int(any(r['process'].returncode for r in children.values()))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--task',required=True,
        choices=['common_%02d'%i for i in range(1,13)])
    raise SystemExit(run(parser.parse_args().task))
