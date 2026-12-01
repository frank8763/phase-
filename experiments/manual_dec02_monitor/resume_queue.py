"""Continue unused qualifications after PRIEST recovery; preserve used filter gates."""
import json
import os
import subprocess
import time
from pathlib import Path

from experiments.manual_dec01_memory import night,overnight as queue
from experiments.manual_dec01_remaining import afternoon_stop
from experiments.manual_dec01_remaining.departure_source_publish import publish
from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.launch_initializer_qualification import identity
from experiments.manual_four_lane.publish_initializer_inputs import enc,save
from experiments.v2334_four_lane_io.entry_support import Group

ROOT=night.REGISTRY.parent


def run():
    night.check_service()
    night.verify_versions()
    Group().close()
    prev=night.read(ROOT/'QUEUE_TRANSFER_COMPLETE.json')
    assert prev['worker_exited'] and prev['original_once_preserved']
    pcbf=night.R/'runs'/night.ROOTS['PCBF']
    assert night.sha(pcbf/'qualification/PCBF/COMPLETION.json')==prev['fixed_closure_sha256']
    assert not (pcbf/'online_qualification/PCBF/ONCE.json').exists()
    save(ROOT/'QUEUE_CONTINUATION_ONCE.json',enc(dict(identity(os.getpid()),attempts=1,registry=night.sha(night.REGISTRY),
        transfer_sha256=night.sha(ROOT/'QUEUE_TRANSFER_COMPLETE.json'),no_numerical_gate_reopened=True)))
    api=transport.api
    def robust(route,*,value=None):
        if value is not None:
            return api(route,value=value)
        return transport.readonly(lambda:api(route),[])
    transport.api=robust
    failed={'PSF':'Online observer NameError after solve, failed completion preserved.',
            'PCBF':'Shared observer defect, online once preserved.'}
    if not (pcbf/'RESULT_REMOTE_CLOSURE.json').is_file():
        try:
            afternoon_stop.archive(pcbf)
        except Exception as error:
            failed['PCBF']+=' Fixed-stop archival: '+repr(error)
    active=[]
    for method in ('PRIEST','SCCR'):
        if time.time()>=night.CUTOFF:break
        root=night.R/'runs'/night.ROOTS[method]
        try:
            if not (root/'ACTUAL_INPUT_RECOVERY.json').exists():
                assert not root.with_name(root.name+'_source_sync').exists()
                publish(ROOT=root,TAG='phase-dec02-matched-'+method.lower()+'-source')
            if not queue.qualify(method):
                failed[method]=night.read(root/'NIGHT_QUALIFICATION.json')
                continue
            queue.experiment({method:night.IDS[0]})
            first=root/'assignments'/method/night.IDS[0]
            if not (first/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
                raise ValueError('First formal result lacks remote closure')
            active.append(method)
        except Exception as error:
            failed[method]=repr(error)
        print(json.dumps(dict(assessed=method,failed=failed,active=active,ledger=queue.status())),flush=True)
    for task in night.IDS[1:]:
        if not active or time.time()>=night.CUTOFF:break
        pending=active.copy()
        while pending and time.time()<night.CUTOFF:
            group={}
            for method in pending:
                cap=night.live_capacity([*group,method])
                if cap['peak']<=cap['cap']:
                    group[method]=task
            if not group:break
            try:
                queue.experiment(group)
            except Exception as error:
                print(repr(error),flush=True)
            for method in group:
                pending.remove(method)
                owner=night.R/'runs'/night.ROOTS[method]/'assignments'/method/task
                if not (owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
                    active.remove(method)
                    failed[method]='Missing formal archive for '+task
    save(ROOT/'PIPELINE_COMPLETION.json',enc(dict(queue.status(),closed=True,failed=failed)))


if __name__=='__main__':run()
