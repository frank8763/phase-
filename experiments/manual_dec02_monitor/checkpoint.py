"""Report only observed Phase workers, verified remote outcomes and pending slots."""
from datetime import datetime
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from experiments.manual_dec01_memory import night
from experiments.manual_dec01_memory.overnight import status
from experiments.manual_four_lane.publish_initializer_inputs import enc

R=night.R
ROOT=night.REGISTRY.parent


def owned(path):
    row=night.read(path)
    state=dict(pid=row['pid'],boot_id=row['boot_id'],start_ticks=row['start_ticks'],live=False)
    proc=Path('/proc')/str(row['pid'])
    if Path('/proc/sys/kernel/random/boot_id').read_text().strip()==row['boot_id']:
        try:
            if (proc/'stat').read_text().rsplit(')',1)[1].split()[19]==str(row['start_ticks']):
                state.update(live=True,cpu=sorted(os.sched_getaffinity(row['pid'])))
        except (FileNotFoundError,ProcessLookupError):
            pass
    return state


def collect():
    snapshot=status()
    stages={}
    ledger={m:{} for m in night.ROOTS}
    counts=Counter(dict(whole=0,valid_refusal=0,technical=0,closed_local=0,running=0))
    classification={'WHOLE_ARRIVAL':'whole','VALID_REFUSAL':'valid_refusal','TECHNICAL_CENSOR':'technical'}
    for method,name in night.ROOTS.items():
        root=R/'runs'/name
        if method in ('PSF','PCBF') and (ROOT/'FILTER_OBSERVER_METHOD_VERSIONS.json').is_file():
            prior=root
            root=R/'runs'/(name+'_observer')
            stage={'prior_fixed_stop':(prior/'qualification'/method/'COMPLETION.json').is_file(),
                   'prior_online_once':(prior/'online_qualification'/method/'ONCE.json').is_file()}
        else:
            stage={}
        for tid in night.IDS:
            assignment=root/'assignments'/method/tid
            if not (assignment/'PILOT_ONCE_CLAIM.json').is_file():continue
            if (assignment/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
                result=night.read(assignment/'AFTERNOON_FORMAL_RESULT.json')
                proof=night.read(assignment/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json')
                assert proof['snapshot_sha256']==result['snapshot_sha256'] and proof['all_actual_Git_block_member_whole_index_SHA']
                verdict=classification[result['classification']]
            elif (assignment/'COMPLETION.json').is_file():verdict='closed_local'
            else:verdict='running'
            ledger[method][tid]=verdict
            counts[verdict]+=1
        for filename in ('ACTUAL_INPUT_RECOVERY.json','READY_REMOTE_CLOSURE.json','DEPARTURE_REMOTE_CLOSURE.json'):
            path=root/filename
            if path.is_file():
                proof=night.read(path)
                stage[filename]=dict(release_id=proof['release_id'],actual_verified=proof['all_actual_Git_block_member_whole_index_SHA'])
        for directory in ('qualification','online_qualification','capacity_qualification','departure_qualification','assignments'):
            for path in (root/directory/method).glob('**/OWNED_CHILD.json'):
                task=path.parent
                claim=next((night.read(task/n) for n in ('ONCE.json','PILOT_ONCE_CLAIM.json') if (task/n).is_file()),{})
                row=dict(owner=owned(path),attempts=claim.get('attempts'),formal=claim.get('formal_assignment',False))
                if (task/'COMPLETION.json').is_file():
                    completion=night.read(task/'COMPLETION.json')
                    report=task/'actual/RESULT.json'
                    if report.is_file() and completion.get('result_sha256')!=night.sha(report):
                        raise ValueError('Completion result SHA changed: '+str(task))
                    data=night.read(report) if report.is_file() else {}
                    row.update(closed=completion.get('closed'),passed=completion.get('passed'),
                               actual_native=data.get('new_actual_native'),replayed_native=data.get('own_replay_native'),
                               independent_audit=(data.get('independent_audit') or {}).get('passed'),
                               first_error=data.get('first_error'))
                stage[str(task.relative_to(root))]=row
        fail=root/'NIGHT_QUALIFICATION.json'
        if fail.is_file():stage['qualification_outcome']=night.read(fail)
        stages[method]=stage
    snapshot.update(counts=dict(counts),per_method=ledger,unexecuted=48-sum(counts.values()),stages=stages,prior_formal48=dict(closed=11,valid_refusals=3,technical=8,whole=0,unexecuted=37),
         prior_common120=dict(closed=83,whole=7,valid_refusals=56,technical=20,unexecuted=37),
         mechanism20='8 whole; paired 2/8 versus 2/8',new8='unexecuted',
         common08_classification='TECHNICAL_CENSOR',memory_comparison_release=464871962,
         cutoff='2026-12-02T07:00:00+08:00',close='2026-12-02T09:00:00+08:00',
         cleaned_capacity_bytes=153718784,registry_sha256=night.sha(night.REGISTRY))
    return snapshot


def replace(path,raw):
    temp=path.with_name('.'+path.name+'.phase-checkpoint.'+str(os.getpid()))
    with temp.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    temp.replace(path)


def checkpoint():
    data=collect()
    replace(ROOT/'LATEST_CHECKPOINT.json',enc(data))
    brief={k:v for k,v in data.items() if k!='stages'}
    brief['checkpoint']='runs/manual_dec02_matched/LATEST_CHECKPOINT.json'
    brief['stage_summary']={m:list(stages) for m,stages in data['stages'].items()}
    replace(R/'runs/v2152_weekend_research_program/LATEST_HANDOFF.md',
            b'# December 2 matched Phase experiment\n\n'+enc(brief))
    current=R/'CURRENT_EXPERIMENT.json'
    contents=night.read(current)
    contents['dec02_matched']=brief
    replace(current,(json.dumps(contents,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode())
    return data


def watch():
    assert os.sched_getaffinity(0)=={5}
    completion = ('OVERNIGHT_CONTINUATION_COMPLETION.json'
                  if (ROOT/'OVERNIGHT_CONTINUATION_ONCE.json').is_file()
                  else 'PIPELINE_COMPLETION.json')
    from experiments.manual_dec02_monitor.summary_markdown import render
    while True:
        render(checkpoint())
        if (ROOT/completion).exists() or time.time()>=night.CLOSE:
            return
        time.sleep(min(885,max(1,night.CLOSE-time.time())))


if __name__=='__main__':
    if sys.argv[1:]==['watch']:watch()
    else:print(json.dumps(checkpoint(),ensure_ascii=False))
