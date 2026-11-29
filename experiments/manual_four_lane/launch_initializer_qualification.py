"""One parallel batch of zero-native startup qualification, no algorithms."""
import gzip
import argparse
import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import time

R=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
ROOT=R/'runs/manual_overnight_source_scope'
METHODS={'PSF':0,'PCBF':1,'SCCR':2}
BOOTSTRAP_FIRST=False
SELECTED_METHODS=None
sha=lambda b:hashlib.sha256(b).hexdigest()


def qualification_task(root,method):
    registry=json.loads((R/'runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json').read_bytes())
    task=dict(next(x['task']for x in registry['tasks']if x['task']['task_id']=='common_01'))
    own=Path(root)/'qualification'/method
    task.update(method=method,run_root=str(own),output=str(own/'actual'),
        run_id='initializer-'+Path(root).name+'-'+method+'-common01',
        initializer_qualification_only=True,models_authorized_for_navigation=False)
    return task


def save(path,value):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    if len(raw)>262144:raise ValueError('QUALIFICATION_CONTROL_METADATA256KIB')
    with Path(path).open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())


def identity(pid):
    return dict(pid=pid,start_ticks=Path('/proc',str(pid),'stat').read_text().split(') ',1)[1].split()[19],
        boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())


def stop(process):
    for sig in (signal.SIGTERM,signal.SIGKILL):
        if process.poll()is not None:return
        try:os.killpg(process.pid,sig)
        except ProcessLookupError:return
        try:process.wait(timeout=5)
        except subprocess.TimeoutExpired:continue


def main():
    if os.sched_getaffinity(0)!={5}:raise ValueError('CPU5_QUALIFICATION_GROUP_OWNER')
    now=time.time()
    if now+200>1795993200:raise ValueError('NO_INITIALIZER_ADMISSION_AT_OR_AFTER_MONDAY07')
    from experiments.manual_four_lane.source_snapshot import load_snapshot
    raw=(ROOT/'FROZEN_SOURCE_INPUTS.json.gz').read_bytes();snapshot=load_snapshot(ROOT/'FROZEN_SOURCE_INPUTS.json.gz')
    recovery=json.loads((ROOT/'ACTUAL_INPUT_RECOVERY.json').read_bytes())
    if recovery.get('snapshot_sha256')!=sha(raw)or recovery.get('every_actual_remote_block_member_whole_index_SHA')is not True:
        raise ValueError('REAL_SOURCE_RECOVERY_BEFORE_ANY_QUALIFICATION_ONCE')
    for n,h in snapshot['files'].items():
        if sha((R/n).read_bytes())!=h:raise ValueError('INPUT_CHANGED_BEFORE_ONCE:'+n)
    if(ROOT/'INITIALIZER_GROUP_ONCE.json').exists():raise ValueError('NO_DUPLICATE_INITIALIZER_SOURCE_BATCH')
    selected=METHODS if SELECTED_METHODS is None else {m:METHODS[m]for m in SELECTED_METHODS}
    for method in selected:
        own=ROOT/'qualification'/method
        if any((own/n).exists()for n in ('ONCE.json','OWNED_CHILD.json','COMPLETION.json','actual')):
            raise ValueError('QUALIFICATION_OWNER_ALREADY_EXISTS:'+method)
    from experiments.v2334_four_lane_io.entry_support import Group
    from experiments.v2302_integrated_psf_capability.assembly import namespace
    group=Group();children={};logs={};sel=selectors.DefaultSelector();error=None
    def drain():
        while sel.get_map():
            for row in children.values():
                if time.monotonic()>row['deadline']and row['process'].poll()is None:
                    row['hard_timeout']=True;stop(row['process'])
            for key,_ in sel.select(.25):
                row=children[key.data];remaining=1024**2-row['bytes']
                if remaining<=0:
                    row['console_cap_hit']=True;stop(row['process']);sel.unregister(key.fileobj);continue
                b=os.read(key.fileobj.fileno(),min(16384,remaining))
                if not b:sel.unregister(key.fileobj);continue
                logs[key.data].write(b);row['bytes']+=len(b)
    try:
        save(ROOT/'INITIALIZER_GROUP_ONCE.json',dict(**identity(os.getpid()),created_unix=now,
            attempts=1,snapshot_sha256=sha(raw),algorithm_starts=0,native_allowed=0,
            scope='FRESH_SOURCE_INITIALIZER_QUALIFICATION_ONLY',development_gate_order_exception_approved=False))
        order=sorted(selected,key=lambda m:m!='SCCR')if BOOTSTRAP_FIRST else list(selected)
        for method in order:
            if time.time()+190>1795993200:break
            cpu=METHODS[method]
            own=ROOT/'qualification'/method
            if snapshot.get('task_metadata_generated_from_frozen_registry')is True:
                own.mkdir(parents=True)
                save(own/'PILOT_TASK.json',qualification_task(ROOT,method))
            out=own/'actual';out.mkdir()
            wall=time.time();mono=time.monotonic();window=dict(started_unix=wall,started_monotonic=mono,
                normal_end_unix=wall+180,absolute_deadline_unix=wall+180,
                hard_stop_monotonic=mono+180,boot_id=identity(os.getpid())['boot_id'])
            save(own/'ONCE.json',dict(**identity(os.getpid()),attempts=1,method=method,
                snapshot_sha256=sha(raw),native_allowed=0,algorithm_starts=0))
            save(own/'WINDOW.json',window)
            save(own/'APPROVAL.json',dict(scope='ZERO_NATIVE_INITIALIZER_QUALIFICATION_ONLY',
                models_authorized=True,maximum_actual_native=0,allowed_task_ids=['common_01'],
                absolute_deadline_unix=wall+180,normal_algorithm_authority=False))
            endpoint=group.endpoint(method)
            cmd=['taskset','-c',str(cpu),'nice','-n','19',
                 *namespace(R,HERE/'qualify_initializer.py',out),'--method',method,'--source-root',str(ROOT)]
            env=dict(os.environ,PHASE_FILTER_METHOD=method,PHASE_REPO=str(R),PYTHONDONTWRITEBYTECODE='1',
                CUDA_VISIBLE_DEVICES='',MUJOCO_GL='osmesa',OMP_NUM_THREADS='1',
                OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
            process=subprocess.Popen(cmd,cwd=R,env=env,stdin=endpoint,stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,start_new_session=True)
            children[method]=dict(process=process,identity=identity(process.pid),own=own,
                bytes=0,deadline=mono+185,console_cap_hit=False)
            save(own/'OWNED_CHILD.json',children[method]['identity'])
            group.attach(method,process)
            logs[method]=(own/'OWNER_CONSOLE.bin').open('xb')
            sel.register(process.stdout,selectors.EVENT_READ,method)
            if BOOTSTRAP_FIRST and method=='SCCR':
                # Two observed common-bootstrap failures justify checking the
                # common import/factory first. No other method's once/window
                # is consumed if it fails; no gate is inherited as passed.
                drain();process.wait(timeout=5)
                result_path=out/'RESULT.json'
                common=json.loads(result_path.read_bytes())if result_path.is_file()else None
                if process.returncode or not common or not common.get('passed'):break
        drain()
        for row in children.values():row['process'].wait(timeout=5)
    except BaseException as e:
        error=repr(e)
        for row in children.values():stop(row['process'])
        raise
    finally:
        sel.close()
        for f in logs.values():f.flush();os.fsync(f.fileno());f.close()
        try:
            for method,row in children.items():
                p=row['own']/'actual/RESULT.json'
                result=json.loads(p.read_bytes())if p.is_file()else None
                save(row['own']/'COMPLETION.json',dict(closed=True,method=method,
                    returncode=row['process'].returncode,host_error=error,identity=row['identity'],
                    console_bytes=row['bytes'],console_cap_hit=row['console_cap_hit'],
                    hard_timeout=row.get('hard_timeout',False),result_sha256=sha(p.read_bytes())if result else None,
                    passed=bool(not error and row['process'].returncode==0 and result and result.get('passed')),
                    algorithm_starts=0,formal48=0,remote_barrier_closed=False))
        finally:
            for parent,child in group.pending.values():parent.close();child.close()
            group.pending.clear()
            for row in children.values():
                if row['process'].poll()is None:stop(row['process'])
            group.close()
    print(json.dumps(dict(scope='ZERO_NATIVE_INITIALIZER_BATCH_CLOSED',
        methods={m:dict(returncode=r['process'].returncode,console_bytes=r['bytes'])for m,r in children.items()},
        unexecuted_methods=sorted(set(METHODS)-set(children)),
        algorithm_starts=0,formal48=0,all_real_gates_still_required_before_algorithms=True)),flush=True)
    return int(any(r['process'].returncode for r in children.values()))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source-root',type=Path,default=ROOT)
    p.add_argument('--bootstrap-first',action='store_true');p.add_argument('--methods',nargs='+',choices=METHODS)
    a=p.parse_args();ROOT=a.source_root.absolute();BOOTSTRAP_FIRST=a.bootstrap_first;SELECTED_METHODS=a.methods
    if SELECTED_METHODS is not None and len(set(SELECTED_METHODS))!=len(SELECTED_METHODS):
        raise ValueError('NO_DUPLICATE_SELECTED_QUALIFICATION_METHOD')
    if ROOT.is_symlink()or not ROOT.is_relative_to(R/'runs')or '..'in ROOT.parts:
        raise ValueError('FRESH_PHASE_SOURCE_ROOT_ONLY')
    raise SystemExit(main())
