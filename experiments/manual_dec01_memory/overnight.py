"""Own the bounded December 2 matched qualification and formal queue on CPU5."""
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from experiments.manual_dec01_memory import night
from experiments.manual_dec01_remaining.afternoon_peer import read,sha
from experiments.manual_four_lane.launch_initializer_qualification import identity
from experiments.manual_four_lane.publish_initializer_inputs import enc,save

R=night.R
ROOT=night.REGISTRY.parent
PKG='experiments.manual_dec01_remaining.'
METHODS=('PRIEST','PSF','PCBF','SCCR')


def pin(method):
    key='matched-'+method.lower()
    return dict(os.environ,PHASE_BATCH_SOURCE=key,PHASE_UNIFIED_PSF_ROOT='batch-'+key)


def invoke(path,module,args,env):
    with path.open('xb') as log:
        proc=subprocess.Popen([sys.executable,'-B','-m',module,*args],env=env,cwd=R,
                              stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        save(path.with_suffix('.child.json'),enc(identity(proc.pid)))
        try:
            rc=proc.wait(timeout=max(1,night.CLOSE-time.time()))
        except subprocess.TimeoutExpired:
            from experiments.manual_four_lane.group_owner import quiesce
            quiesce(proc)
            raise
    return rc


def qualify(method):
    from experiments.manual_dec01_remaining import afternoon_stop,afternoon_ready,departure_gate
    from experiments.manual_dec01_remaining.departure_archive_recovery import ready
    root=R/'runs'/night.ROOTS[method]
    env=pin(method)
    stage='fixed'
    try:
        code=invoke(root/'QUALIFICATION_LAUNCHER_CONSOLE.bin','experiments.manual_four_lane_batch.qualification',[method],env)
        if (root/'qualification'/method/'actual/RESULT.json').exists():
            afternoon_stop.archive(root)
        if code or not read(root/'ROUND_RESULT.json')['passed']:
            raise ValueError('Fixed stop, replay or audit failed')
        stage='online'
        if method in ('PSF','PCBF'):
            code=invoke(root/'ONLINE_CONSOLE.bin','experiments.manual_four_lane_batch.online_round',[],env)
        else:
            code=invoke(root/'ONLINE_CONSOLE.bin',PKG+'afternoon_peer',['owner',str(root),method],env)
        if code or not read(root/'online_qualification'/method/'COMPLETION.json')['passed']:
            raise ValueError('Actual online method qualification failed')
        stage='capacity'
        code=invoke(root/'CAPACITY_CONSOLE.bin',PKG+'afternoon_capacity',['owner',str(root),method],env)
        if code or not read(root/'capacity_qualification'/method/'COMPLETION.json')['passed']:
            raise ValueError('Full-capacity fixture failed')
        stage='ready'
        try:
            afternoon_ready.complete(root,method)
        except RuntimeError:
            if not (root.with_name(root.name+'_ready_sync')/'RELEASE_RESPONSE.json').is_file():
                raise
            ready(root,method)
        if method=='PRIEST':
            stage='departure'
            code=invoke(root/'DEPARTURE_CONSOLE.bin','experiments.manual_four_lane.group_owner',
                        ['--batch-priest','common_07','--priest-departure-qualification'],env)
            dep=root/'departure_qualification/PRIEST/common_07'
            if (dep/'COMPLETION.json').exists():
                departure_gate.archive(root)
            if code:
                raise ValueError('Same-source movement fixture failed')
            departure_gate.verify_admission(root,sha(root/'FROZEN_SOURCE_INPUTS.json.gz'))
        save(root/'NIGHT_QUALIFICATION.json',enc(dict(passed=True,snapshot_sha256=sha(root/'FROZEN_SOURCE_INPUTS.json.gz'))))
        return True
    except Exception as error:
        save(root/'NIGHT_QUALIFICATION.json',enc(dict(passed=False,stage=stage,error=repr(error))))
        return False


def status():
    tally=dict(whole=0,valid_refusal=0,technical=0,running=0,closed_local=0)
    per_method={}
    for method in METHODS:
        root=R/'runs'/night.ROOTS[method]
        done={}
        for task in night.IDS:
            own=root/'assignments'/method/task
            if not (own/'PILOT_ONCE_CLAIM.json').exists():
                continue
            if (own/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
                report=read(own/'AFTERNOON_FORMAL_RESULT.json')
                proof=read(own/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json')
                assert proof['snapshot_sha256']==report['snapshot_sha256'] and proof['all_actual_Git_block_member_whole_index_SHA']
                verdict={'WHOLE_ARRIVAL':'whole','VALID_REFUSAL':'valid_refusal','TECHNICAL_CENSOR':'technical'}[report['classification']]
            else:
                verdict='closed_local' if (own/'COMPLETION.json').is_file() else 'running'
            done[task]=verdict
            tally[verdict]+=1
        per_method[method]=done
    return dict(checked=datetime.now().astimezone().isoformat(),total=48,unexecuted=48-sum(tally.values()),
                counts=tally,per_method=per_method)


def experiment(assignments):
    from experiments.manual_dec01_remaining.afternoon_formal import close
    from experiments.manual_dec01_remaining.departure_archive_recovery import recover
    budget=night.reserve(assignments)
    tag='_'.join(m.lower()+'-'+tid for m,tid in assignments.items())
    argv=[v for m,tid in assignments.items() for v in ('--batch-'+m.lower(),tid)]
    env=dict(pin(next(iter(assignments))),PHASE_UNIFIED_PSF_ROOT='batch-matched-group')
    save(ROOT/(tag+'_RESERVATION.json'),enc(budget))
    rc=invoke(ROOT/(tag+'.console'),'experiments.manual_four_lane.group_owner',argv,env)
    for method,tid in assignments.items():
        root=R/'runs'/night.ROOTS[method]
        owner=root/'assignments'/method/tid
        if not (owner/'COMPLETION.json').is_file():
            save(owner/'LAUNCH_FAILURE.json',enc(dict(returncode=rc,group_log=tag+'.console',
                  formal_once=(owner/'PILOT_ONCE_CLAIM.json').exists())))
            continue
        try:
            close(root,method,tid)
        except RuntimeError:
            out=owner/'formal_sync'
            if not (out/'RELEASE_RESPONSE.json').is_file():
                raise
            proof=recover(out)
            save(owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json',enc(proof))
    return status()


def run():
    from experiments.manual_dec01_remaining.departure_source_publish import publish
    night.check_service()
    night.verify_versions()
    save(ROOT/'PIPELINE_ONCE.json',enc(dict(identity(os.getpid()),attempts=1,registry_sha256=sha(night.REGISTRY),
         versions_sha256=sha(night.VERSIONS),new_cutoff=night.CUTOFF,close=night.CLOSE)))
    active=set()
    failed={}
    # Any admitted method gets a first assignment immediately. A subsequent
    # matched wave includes each qualified lane once before it advances again.
    for method in METHODS:
        if time.time()>=night.CUTOFF:
            break
        root=R/'runs'/night.ROOTS[method]
        try:
            publish(ROOT=root,TAG='phase-dec02-matched-'+method.lower()+'-source')
            if not qualify(method):
                failed[method]=read(root/'NIGHT_QUALIFICATION.json')
                continue
            experiment({method:night.IDS[0]})
            if (root/'assignments'/method/night.IDS[0]/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
                active.add(method)
            else:
                failed[method]='First formal entry failed before verified archival'
        except Exception as error:
            failed[method]=repr(error)
        print(json.dumps(dict(method=method,active=sorted(active),failed=failed,ledger=status())),flush=True)
    for tid in night.IDS[1:]:
        remaining=[m for m in METHODS if m in active]
        while remaining and time.time()<night.CUTOFF:
            group={}
            for m in remaining:
                capacity=night.live_capacity([*group,m])
                if capacity['peak']<=capacity['cap']:
                    group[m]=tid
            if not group:
                break
            try:
                experiment(group)
            except Exception as error:
                for m in group: failed[m]=repr(error)
            for m in group:
                remaining.remove(m)
                owner=R/'runs'/night.ROOTS[m]/'assignments'/m/tid
                if not (owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
                    active.discard(m)
                    failed.setdefault(m,'Unclosed formal launch or archive')
            print(json.dumps(status()),flush=True)
        if time.time()>=night.CUTOFF or not active:
            break
    save(ROOT/'PIPELINE_COMPLETION.json',enc(dict(status(),failed=failed,closed=True)))
    return int(bool(failed))


if __name__=='__main__':
    raise SystemExit(run())
