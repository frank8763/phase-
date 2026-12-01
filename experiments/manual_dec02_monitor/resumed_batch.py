"""Finish the filtered readiness gates and schedule matched pairs on the next safe boundary."""
import os
import sys
import time

from experiments.manual_dec01_memory import night
from experiments.manual_dec02_filters.observer_view import command
from experiments.manual_dec02_filters.schedule import launch
from experiments.manual_dec02_monitor.amended_host import detached_command
from experiments.manual_dec02_monitor.checkpoint import checkpoint
from experiments.manual_dec02_monitor.resume_filters import pending
from experiments.manual_dec02_monitor.summary_markdown import render
from experiments.manual_four_lane.launch_initializer_qualification import identity
from experiments.manual_four_lane.publish_initializer_inputs import enc,save
from experiments.v2334_four_lane_io.entry_support import Group

ROOT = night.REGISTRY.parent
FILTERS = ('PSF', 'PCBF')
ACTORS = ('SCCR', 'PRIEST')
RUN_MARKER = 'PHASE_DEC02_FILTER_RESUME_CHILD'
ONCE = ROOT/'FILTER_RESUMED_QUEUE_ONCE.json'


def root(method):
    name=night.ROOTS[method]
    if method in FILTERS and not name.endswith('_observer'):
        name+='_observer'
    return night.R/'runs'/name


def target(method,task):
    return root(method)/'assignments'/method/task


def available(method):
    q=root(method)/'NIGHT_QUALIFICATION.json'
    p=root(method)/'READY_REMOTE_CLOSURE.json'
    return (q.is_file() and p.is_file() and night.read(q)['passed']
            and night.read(p)['all_actual_Git_block_member_whole_index_SHA'])


def should_takeover(operation,method,rest):
    return (operation=='run' and method in ACTORS and rest==[method,night.IDS[1]]
            and not os.environ.get(RUN_MARKER) and not ONCE.exists()
            and any(pending(root(m),m) for m in FILTERS))


def stage(operation, method, args):
    arguments=['-m','experiments.manual_dec02_monitor.night_continue','worker',operation,method,*args]
    label='_'.join(('resumed',operation,method,*args))
    if method not in FILTERS:
        os.environ[RUN_MARKER]='1'
        try:
            return launch([sys.executable,'-B',*arguments],label)
        finally:
            os.environ.pop(RUN_MARKER,None)
    cmd=command(arguments)
    index=cmd.index('--chdir')
    cmd[index:index]=['--dev','/dev']
    return launch([*detached_command('phase-dec02-filter-observer.service'),
                   '--setenv='+RUN_MARKER+'=1','--wait','--pipe',
                   '/usr/bin/aa-exec','-p','chatgpt','--',*cmd],label)


def run():
    night.check_service()
    night.verify_versions()
    Group().close()
    assert time.time()<night.CUTOFF
    save(ONCE,enc(dict(identity(os.getpid()),attempts=1,registry_sha256=night.sha(night.REGISTRY),
                   old_gate_consumption_preserved=True,cutoff=night.CUTOFF,close=night.CLOSE)))
    ready={method for method in (*FILTERS,*ACTORS) if available(method)}
    failure={}

    def can_start():
        return time.time()<night.CUTOFF and time.time()+5410<night.CLOSE

    def formal(methods,task):
        requested=[]
        for m in methods:
            owner=target(m,task)
            if (owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
                continue
            if (owner/'PILOT_ONCE_CLAIM.json').is_file():
                failure[m]=dict(task=task,stage='prior_formal_barrier')
                ready.discard(m)
                continue
            requested.append(m)
        if not requested or not can_start():
            return
        rc=stage('run',requested[0],[x for m in requested for x in (m,task)])
        print('Resumed formal',task,requested,rc,flush=True)
        for m in requested:
            if not (target(m,task)/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
                failure[m]=dict(task=task,stage='formal_archive',returncode=rc)
                ready.discard(m)
        render(checkpoint())

    for method in FILTERS:
        if not can_start():
            break
        if method not in ready and pending(root(method),method):
            rc=stage('resume-filter',method,[])
            if rc==0 and available(method):
                ready.add(method)
            else:
                failure[method]=dict(stage='same_source_qualification_continuation',returncode=rc)
            print('Resumed filter gates',method,rc,flush=True)
            render(checkpoint())
        if method in ready:
            formal([method],night.IDS[0])

    for task in night.IDS[1:]:
        if not ready or not can_start():
            break
        for pair in (ACTORS,FILTERS):
            methods=[m for m in pair if m in ready]
            if methods and can_start():
                formal(methods,task)
    snapshot=checkpoint()
    save(ROOT/'FILTER_RESUMED_QUEUE_COMPLETION.json',enc(dict(snapshot,closed=True,failures=failure)))
    render(snapshot)
    first=night.IDS[1]
    return 0 if all((target(m,first)/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file() for m in ACTORS) else 1
