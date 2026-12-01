"""Continue unused matched assignments after the original archive is recovered."""
from pathlib import Path
import os
import subprocess
import sys
import time

from experiments.manual_dec01_memory import night
from experiments.manual_dec02_filters.observer_view import command
from experiments.manual_dec02_filters.schedule import launch
from experiments.manual_dec02_monitor.amended_host import detached_command
from experiments.manual_dec02_monitor.checkpoint import checkpoint
from experiments.manual_four_lane.launch_initializer_qualification import identity
from experiments.manual_four_lane.publish_initializer_inputs import enc,save
from experiments.v2334_four_lane_io.entry_support import Group

ROOT=night.REGISTRY.parent
FILTERS={'PSF','PCBF'}
ORDER=('SCCR','PSF','PCBF','PRIEST')


def lane_root(method):
    return night.R/'runs'/(night.ROOTS[method]+('_observer' if method in FILTERS else ''))


def formal_owner(method, task):
    return night.R/'runs'/night.ROOTS[method]/'assignments'/method/task


def archived_formal(method, task):
    owner = formal_owner(method, task)
    proof = owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json'
    if not proof.is_file():
        return False
    checked=night.read(proof)
    outcome=night.read(owner/'AFTERNOON_FORMAL_RESULT.json')
    once=night.read(owner/'PILOT_ONCE_CLAIM.json')
    return (outcome['task']==task and outcome['method']==method and once['formal_assignment'] is True
            and checked['all_actual_Git_block_member_whole_index_SHA'] is True
            and checked['snapshot_sha256']==outcome['snapshot_sha256']
            and outcome['completion_sha256']==night.sha(owner/'COMPLETION.json'))


def reservations(operation, rest):
    if operation!='run':
        return rest,None

    from experiments.manual_dec01_memory import overnight
    from experiments.manual_dec02_monitor.parallel_group import COMPATIBLE, reserve

    assignments=dict(zip(rest[::2],rest[1::2],strict=True))
    opportunistic=len(assignments)==1
    if opportunistic:
        method,task=next(iter(assignments.items()))
        if archived_formal(method,task):
            return rest,True
        if task in night.IDS[1:]:
            pair=next(allowed for allowed in COMPATIBLE if method in allowed)
            other,=pair-{method}
            owner=formal_owner(other,task)
            previous=night.IDS[night.IDS.index(task)-1]
            if (not (owner/'PILOT_ONCE_CLAIM.json').exists() and archived_formal(other,previous)
                    and not any((owner/key).exists() for key in ('execution.lock','COMPLETION.json'))
                    and night.read(owner.parents[2]/'NIGHT_QUALIFICATION.json')['passed']):
                assignments[other]=task

    for name,task in list(assignments.items()):
        if archived_formal(name,task):
            del assignments[name]
    if not assignments:
        return rest,True
    if len(assignments)==1:
        return [item for pair in assignments.items() for item in pair],None

    try:
        reserve(assignments)
    except ValueError as error:
        if opportunistic:
            print('Proceed on the assigned lane after joint quota refusal',str(error),flush=True)
            return rest,None
        raise
    invoke=overnight.invoke

    def launch_group(path,module,args,env):
        if module=='experiments.manual_four_lane.group_owner':
            module='experiments.manual_dec02_monitor.parallel_group'
        return invoke(path,module,args,env)

    night.reserve=reserve
    overnight.invoke=launch_group
    return [item for pair in assignments.items() for item in pair],None


def verify_archived_assignments(rest):
    from experiments.manual_dec02_monitor.verify_formal import verify

    for method,task in zip(rest[::2],rest[1::2],strict=True):
        owner=formal_owner(method,task)
        path=owner/'POST_ARCHIVE_VERIFICATION.json'
        if path.is_file() or not archived_formal(method,task):
            continue
        result=verify(owner)
        fields=('method','task','classification','release','members','blocks','fully_recorded',
                'replayed','audit_passed','raw_record')
        save(path,enc({key:result[key] for key in fields}))
        print('Verified closure',method,task,result['classification'],
              'recorded',result['fully_recorded'],'replayed',result['replayed'],
              'audit',result['audit_passed'],'release',result['release'],flush=True)


def worker(operation,method,rest):
    from experiments.manual_four_lane import publish as transport
    from experiments.manual_native_prediction_verification import publish_closed
    from experiments.manual_dec01_remaining import departure_archive_recovery
    from experiments.manual_dec02_filters import lane
    import time

    api=transport.api

    def fresh(route, *, value=None):
        if value is not None:
            return api(route,value=value)
        if '/git/blobs/' in route:
            sep='&' if '?' in route else '?'
            route+=sep+'phase_read='+str(time.time_ns())
        return api(route)

    transport.api=fresh

    def retry_download(module):
        asset=module.asset_transfer
        def download(url, *, source=None, target=None):
            if target is None:
                return asset(url,source=source)
            sep='&' if '?' in url else '?'
            return transport.readonly(lambda:asset(url+sep+'phase_asset='+str(time.time_ns()),target=target),[])
        module.asset_transfer=download

    retry_download(publish_closed)
    retry_download(departure_archive_recovery)
    if operation=='run' and method not in FILTERS:
        from experiments.manual_dec02_monitor import resumed_batch
        if resumed_batch.should_takeover(operation,method,rest):
            return resumed_batch.run()
    if operation=='resume-filter':
        from experiments.manual_dec02_monitor.resume_filters import complete
        return complete(method)
    rest,already_closed=reservations(operation,rest)
    if already_closed:
        print('Formal assignment already closed by the Phase group',rest,flush=True)
        return 0
    try:
        rc=lane.main(operation,method,rest)
    except (RuntimeError, ValueError) as error:
        if operation != 'run':
            raise
        from experiments.manual_dec02_monitor.resume_formal_archive import finish
        assignments = dict(zip(rest[::2],rest[1::2],strict=True))
        recovered = False
        for selected,task in assignments.items():
            owner=night.R/'runs'/night.ROOTS[selected]/'assignments'/selected/task
            if (owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
                continue
            summary=owner/'AFTERNOON_FORMAL_RESULT.json'
            once=owner/'formal_sync/PUBLICATION_ONCE.json'
            if not summary.is_file() or not once.is_file() or time.time()>=night.read(once)['deadline_unix']:
                raise
            print('Recover original publication for',selected,task,repr(error),flush=True)
            commit=transport.run(['git','log','-1','--format=%H','--',str(summary.relative_to(night.R))]).stdout.decode().strip()
            finish(owner,commit)
            recovered = True
        if not recovered:
            raise
        rc=0
    if operation=='run':
        verify_archived_assignments(rest)
    return rc


def run():
    night.check_service()
    Group().close()
    assert time.time()<night.CUTOFF
    first=lane_root('PRIEST')/'assignments/PRIEST/dec02_01'
    proof=night.read(first/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json')
    assert proof['all_actual_Git_block_member_whole_index_SHA']
    for method in ('PSF','PCBF','SCCR'):
        assert not (lane_root(method)/'qualification'/method/'ONCE.json').exists()
    own=ROOT/'OVERNIGHT_CONTINUATION_ONCE.json'
    save(own,enc(dict(identity(os.getpid()),attempts=1,source_registry=night.sha(night.REGISTRY),
           first_closed_release=proof['release_id'],cutoff=night.CUTOFF,close=night.CLOSE)))

    ready={'PRIEST'}
    failed={}

    def execute(operation,method,rest=()):
        args=['-m',__spec__.name,'worker',operation,method,*rest]
        label='_'.join(('overnight',operation,method,*rest))
        if method not in FILTERS:
            return launch([sys.executable,'-B',*args],label)
        cmd=command(args)
        i=cmd.index('--chdir')
        cmd[i:i]=['--dev','/dev']
        return launch([*detached_command('phase-dec02-filter-observer.service'),
                       '--wait','--pipe','/usr/bin/aa-exec','-p','chatgpt','--',*cmd],label)

    def formal(methods,task):
        if time.time()>=night.CUTOFF or time.time()+5400>night.CLOSE:
            return
        args=[value for method in methods for value in (method,task)]
        code=execute('run',methods[0],args)
        for method in methods:
            owner=lane_root(method)/'assignments'/method/task
            proof_path=owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json'
            if not proof_path.is_file():
                failed[method]=dict(stage='formal_archive',task=task,returncode=code)
                ready.discard(method)
        print('Formal group',methods,task,code,flush=True)
        checkpoint()

    for method in ORDER[:-1]:
        if time.time()>=night.CUTOFF or time.time()+5410>night.CLOSE:
            break
        code=execute('qualify',method)
        if code:
            failed[method]=dict(stage='qualification',returncode=code)
        else:
            ready.add(method)
            formal([method],night.IDS[0])
        print('Qualified',sorted(ready),'failed',failed,flush=True)
        checkpoint()

    for task in night.IDS[1:]:
        if not ready or time.time()>=night.CUTOFF:
            break
        pending=[m for m in ORDER if m in ready]
        if FILTERS<=set(pending):
            size=night.live_capacity(('PSF','PCBF'))
            if size['peak']<=size['cap']:
                formal(['PSF','PCBF'],task)
                pending=[m for m in pending if m not in FILTERS]
        for method in pending:
            formal([method],task)
    save(ROOT/'OVERNIGHT_CONTINUATION_COMPLETION.json',enc(dict(checkpoint(),failures=failed,closed=True)))


def start():
    assert not (ROOT/'OVERNIGHT_CONTINUATION_ONCE.json').exists() and time.time()<night.CUTOFF
    assert (lane_root('SCCR')/'ACTUAL_INPUT_RECOVERY.json').is_file()
    Group().close()
    status=subprocess.check_output(['systemctl','--user','show',night.UNIT,'-p','ActiveState','--value'],text=True).strip()
    assert status=='inactive'
    subprocess.run([*detached_command(night.UNIT),'--no-block',
                    '--property=StandardOutput=append:'+str(ROOT/'OVERNIGHT_CONTINUATION_CONSOLE.bin'),
                    '--property=StandardError=inherit','/usr/bin/aa-exec','-p','chatgpt','--',
                    sys.executable,'-B','-m',__spec__.name,'run'],check=True)


if __name__=='__main__':
    op,*args=sys.argv[1:]
    if op=='worker':
        raise SystemExit(worker(args[0],args[1],args[2:]))
    if op=='start':
        start()
    elif op=='run':
        run()
    else:
        raise ValueError(op)
