"""At the end of the detached run, archive the ledger and its recovery code once."""
import os
from pathlib import Path
import subprocess
import time

from experiments.manual_dec01_memory import night
from experiments.manual_dec02_monitor.checkpoint import checkpoint, owned
from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.v2334_four_lane_io.entry_support import Group

R=night.R
ROOT=night.REGISTRY.parent


def report():
    data=checkpoint()
    sources={}
    formal=[]
    for method,name in night.ROOTS.items():
        p=R/'runs'/(name+('_observer' if method in ('PSF','PCBF') else ''))
        paths={key:p/key for key in ('ACTUAL_INPUT_RECOVERY.json','RESULT_REMOTE_CLOSURE.json','READY_REMOTE_CLOSURE.json')}
        sources[method]={key:value['release_id'] for key,q in paths.items() if q.is_file()
                         and (value:=night.read(q))['all_actual_Git_block_member_whole_index_SHA']}
        for task,status in data['per_method'][method].items():
            owner=p/'assignments'/method/task
            path=owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json'
            row=dict(method=method,task=task,status=status)
            if path.is_file():
                proof=night.read(path)
                assert proof['all_actual_Git_block_member_whole_index_SHA']
                row.update(commit=proof['commit'],release_id=proof['release_id'],release_url=proof['release_url'],
                           snapshot_sha256=proof['snapshot_sha256'],members=proof['members'],blocks=proof['blocks'])
            formal.append(row)
    terminal=ROOT/'OVERNIGHT_CONTINUATION_COMPLETION.json'
    return dict(data,source_releases=sources,formal=sorted(formal,key=lambda x:(x['task'],x['method'])),
                pipeline_terminal=night.read(terminal) if terminal.is_file() else None)


def run():
    assert os.sched_getaffinity(0)=={5}
    once=ROOT/'OVERNIGHT_CONTINUATION_ONCE.json'
    sync=ROOT.with_name(ROOT.name+'_overnight_summary_sync')
    assert not sync.exists()
    while time.time()<night.CLOSE:
        status=subprocess.check_output(['systemctl','--user','show',night.UNIT,'-p','ActiveState','--value'],text=True).strip()
        if once.is_file() and not owned(once)['live'] and status in ('inactive','failed'):
            try:
                Group().close()
                break
            except BlockingIOError:
                pass
        time.sleep(10)
    if time.time()>=night.CLOSE:
        return
    terminal=ROOT/'OVERNIGHT_ARCHIVE_LEDGER.json'
    save(terminal,enc(report()))
    if time.time()+60>=night.CLOSE:
        return
    pending=[terminal,ROOT/'CAPACITY_AMENDMENT_76GIB.json',ROOT/'PRIEST_DEC02_01_NOMINAL_REFUSAL_READBACK.json',
             ROOT/'OVERNIGHT_CONTINUATION_ONCE.json',*Path(__file__).parent.glob('*.py')]
    files=sorted(str(p.relative_to(R)) for p in pending)
    original=transport.api
    def api(path, *, value=None):
        if value is not None:
            return original(path,value=value)
        sep='&' if '?' in path else '?'
        return transport.readonly(lambda:original(path+sep+'phase_read='+str(time.time_ns())), [])
    transport.api=api
    from experiments.manual_dec01_remaining.recover_publication import publish_fresh
    proof=publish_fresh(root=sync,tag='phase-dec02-matched-overnight-ledger',code=files,members=files,
                       summary=dict(commit_message='Archive December 2 matched cohort ledger',
                           release_name='December 2 matched cohort ledger',
                           release_body='Actual matched assignment outcomes and existing verified release references.'))
    save(ROOT/'OVERNIGHT_ARCHIVE_LEDGER_REMOTE_CLOSURE.json',enc(proof))


if __name__=='__main__':
    run()
