"""Run the new confirmation slots and retain technical censors for every method."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from experiments.manual_dec01_memory import night
from experiments.manual_dec02_filters.observer_view import MANIFEST,command
from experiments.manual_four_lane.launch_initializer_qualification import identity
from experiments.manual_four_lane.publish_initializer_inputs import enc,save

ROOT=night.REGISTRY.parent


def launch(args,label):
    log=ROOT/(label+'.bin')
    with log.open('xb') as stream:
        p=subprocess.Popen(args,stdout=stream,stderr=subprocess.STDOUT,cwd=night.R,start_new_session=True)
        save(ROOT/(label+'.child.json'),enc(identity(p.pid)))
        try:return p.wait(timeout=max(1,night.CLOSE-time.time()))
        except subprocess.TimeoutExpired:
            from experiments.manual_four_lane.group_owner import quiesce
            quiesce(p)
            raise


def run():
    from experiments.v2334_four_lane_io.entry_support import Group
    group=Group();group.close()
    assert time.time()<night.CUTOFF and (ROOT/'FILTER_HANDOFF_COMPLETE.json').is_file()
    assert night.read(MANIFEST.parent/'SAVED_OBSERVER_VALIDATION.json')['passed']
    assert (ROOT/'FILTER_OBSERVER_METHOD_VERSIONS.json').is_file()
    claim=ROOT/'AMENDED_QUEUE_ONCE.json'
    save(claim,enc(dict(identity(os.getpid()),attempts=1,registry=night.sha(night.REGISTRY),
            versions=night.sha(ROOT/'FILTER_OBSERVER_METHOD_VERSIONS.json'),original_versions=night.sha(night.VERSIONS),
            cutoff=night.CUTOFF,close=night.CLOSE)))
    filters={'PSF','PCBF'}
    def execute(op,method,rest=()):
        args=['-m','experiments.manual_dec02_filters.lane',op,method,*rest]
        if method in filters:
            argv=command(args)
        else:
            argv=[sys.executable,'-B',*args]
        label='_'.join((op,method,*rest))
        return launch(argv,label)
    ready=[]
    failures={}
    def assignment(methods,tid):
        args=[part for m in methods for part in (m,tid)]
        rc=execute('run',methods[0],args)
        for m in methods:
            root=night.R/'runs'/(night.ROOTS[m]+('_observer' if m in filters else ''))
            archive=root/'assignments'/m/tid/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json'
            if not archive.is_file():
                failures[m]=dict(operation='formal entry or remote closure',task=tid,group_returncode=rc)
                if m in ready:ready.remove(m)
    for method in ('PRIEST','PSF','PCBF','SCCR'):
        if time.time()>=night.CUTOFF:break
        code=execute('qualify',method)
        if code:
            failures[method]=dict(operation='qualification',returncode=code)
        else:
            ready.append(method)
            if time.time()<night.CUTOFF:assignment([method],night.IDS[0])
        print(json.dumps(dict(method=method,ready=ready,failures=failures)),flush=True)
    for tid in night.IDS[1:]:
        if not ready or time.time()>=night.CUTOFF:break
        pending=list(ready)
        while pending and time.time()<night.CUTOFF:
            first=pending[0]
            methods=[first]
            if first in filters:
                for m in pending[1:]:
                    size=night.live_capacity([*methods,m])
                    if m in filters and size['peak']<=size['cap']:methods.append(m)
            if night.live_capacity(methods)['peak']>44*1024**3:
                failures[first]=dict(operation='global capacity',task=tid)
                pending.remove(first)
                continue
            assignment(methods,tid)
            for m in methods:pending.remove(m)
    from experiments.manual_dec02_monitor.checkpoint import checkpoint
    save(ROOT/'PIPELINE_COMPLETION.json',enc(dict(checkpoint(),closed=True,failures=failures)))


if __name__=='__main__':run()
