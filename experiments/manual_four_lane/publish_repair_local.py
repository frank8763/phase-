"""Local side of one repair publication; network actions are external CLI.

Every member/cache byte is checked against actual downloaded Release assets
before deleting any new transport or inactive bytecode duplicate. No model,
source qualification, old Release query or experimental once is performed.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time

from experiments.manual_four_lane import publish as t
from experiments.manual_four_lane.publish_owner import ident

R=t.R;HERE=Path(__file__).resolve().parent
OUT=R/'runs/manual_audit_clock_producer_sync'
KEY='manual_audit_clock_repair'
TAG='phase-manual-audit-clock-producer-repair-20261129'
ARCHIVE='AUDIT_CLOCK_PRODUCER_REPAIR.tar.gz'
INDEX='AUDIT_CLOCK_PRODUCER_REPAIR.INDEX.json'
PARENT='7f89b9b5d774bce59d8ef766d700857b39775aa5'
PLAN=OUT/'PLAN.json'


def read(p):return json.loads(Path(p).read_bytes())
def put(p,v):t.atomic(Path(p),t.encoded(v))
def handoff(proof):t.handoff(proof)


def prepare():
    if OUT.exists():raise ValueError('NO_DUPLICATE_REPAIR_PUBLICATION')
    if t.run(['git','rev-parse','HEAD']).stdout.decode().strip()!=PARENT:raise ValueError('HEAD_CHANGED')
    if t.run(['git','diff','--cached','--name-only']).stdout.strip():raise ValueError('FOREIGN_INDEX')
    current=read(R/'CURRENT_EXPERIMENT.json');record=current[KEY]
    if record.get('publication')!='LOCAL_PENDING_NEW_SCOPE_PUBLICATION':raise ValueError('REPAIR_ALREADY_PUBLISHED')
    original702_not_requalified=True
    actual=int(t.run(['du','-sx','-B1',str(R/'runs')],timeout=30).stdout.split()[0])
    charged=max(15011893248+8388608+8388608,actual)
    peak=charged+272*1024**2+512*1024**2
    if peak>16*1024**3:raise ValueError('TRANSPORT_AND_ROOT_EXCEED16GIB')
    # No future model slices are admitted here. This is transport capacity only.
    from experiments.v2334_four_lane_io.entry_support import Group
    group=Group();group.close()
    caches=current['manual_four_lane_production_owner']['new_cache_cleanup_candidates']
    for row in caches:
        if ident(R/row['path'])!=row:raise ValueError('CACHE_CHANGED_RETAIN_ALL')
    cache=HERE/'__pycache__';st=cache.stat()
    started=time.time()
    proof=dict(scope='AUDIT_CLOSE_CLOCK_AND_SCCR_PRODUCER_REPAIR',claims='',
        original_IO_start=started,original_IO_deadline=started+900,parent=PARENT,
        algorithm_starts=0,formal48=0,source_model_runtime_optimizer_once=0,
        global_cap_bytes=16*1024**3,task_cap_bytes=224*1024**2,
        IO_cap_bytes=272*1024**2,root_reserve_bytes=512*1024**2,
        transport_peak_upper=peak,actual_runs_allocated=actual,Source_admission=False)
    record.update(publication='SYNC_STARTED_ONCE',original_IO_start=started,
        original_IO_deadline=started+900,source_precharge_bytes=65536,
        preparation_charge_with_hold=4653056)
    put(R/'CURRENT_EXPERIMENT.json',current);handoff(proof)
    changed=t.run(['git','diff','--name-only','HEAD','--',str(HERE.relative_to(R))]).stdout.decode().splitlines()
    new=t.run(['git','ls-files','--others','--exclude-standard','--',str(HERE.relative_to(R))]).stdout.decode().splitlines()
    names=sorted(set(changed+new+['CURRENT_EXPERIMENT.json','RESEARCH_STATUS.md',str(t.H.relative_to(R))]))
    for n in names:
        if n not in ('CURRENT_EXPERIMENT.json','RESEARCH_STATUS.md',str(t.H.relative_to(R)))and Path(n).parent!=HERE.relative_to(R):
            raise ValueError('UNEXPECTED_SOURCE_MEMBER')
    members={n:(R/n).read_bytes()for n in names}
    for row in caches:members[row['path']]=(R/row['path']).read_bytes()
    members['RESULTS/EXACT_NEW_INACTIVE_CACHE_CANDIDATES.json']=t.encoded(caches)
    members['RESULTS/REPAIR_AND_INCOMPLETE_QUALIFICATION.json']=t.encoded({n:record[n]for n in ('state','fixed','remaining','algorithm_starts','formal48')})
    t.ARCHIVE=ARCHIVE
    archive,index=t.package(members)
    if len(archive)+len(index)>16*1024**2:raise ValueError('BOUNDED_TRANSPORT_TOO_LARGE')
    OUT.mkdir()
    for name,raw in [(ARCHIVE,archive),(INDEX,index)]:
        with (OUT/name).open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    plan=dict(proof=proof,names=names,archive_name=ARCHIVE,index_name=INDEX,
        archive_identity=ident(OUT/ARCHIVE),index_identity=ident(OUT/INDEX),caches=caches,
        cache_directory_identity=[st.st_dev,st.st_ino],
        release_tag=TAG,member_count=len(members),all_input_sha={n:t.sha(b)for n,b in members.items()},
        source_precharge_total=458752,IO_only_not_new_vehicle_admission=True,
        original702_not_requalified=original702_not_requalified)
    if sum(p.lstat().st_blocks*512 for p in [HERE,*HERE.rglob('*')])>458752:raise ValueError('PREPARATION_PRECHARGE_EXCEEDED')
    put(PLAN,plan)
    t.run(['git','add','-f','--',*names])
    staged=t.run(['git','diff','--cached','--name-only']).stdout.decode().splitlines()
    if set(staged)!=set(names):raise ValueError('EXPLICIT_INDEX_MISMATCH')
    t.run(['git','commit','-m','Repair audit closure time admission and SCCR producer identity binding'])
    commit=t.run(['git','rev-parse','HEAD']).stdout.decode().strip()
    proof.update(commit=commit,claims='SC',archive_sha256=t.sha(archive),index_sha256=t.sha(index))
    plan['proof']=proof;put(PLAN,plan);handoff(proof)
    spec=dict(tag_name=TAG,target_commitish=commit,name='Audit closure clock and SCCR producer binding repair',
        draft=False,prerelease=False,
        body='Two implementation repairs: preserve normal1200s while allowing original independent-audit600s cutoff; pin SCCR own producer rather than absent common directory file. Source/physical qualification remains incomplete. Actual algorithms0; formal tasks0/48.')
    put(OUT/'RELEASE_SPEC.json',spec)
    print(json.dumps(dict(commit=commit,branch=t.run(['git','symbolic-ref','--short','HEAD']).stdout.decode().strip(),
        out=str(OUT),tag=TAG,archive_bytes=len(archive),index_bytes=len(index),selected_files=len(names),
        original_IO_deadline=proof['original_IO_deadline']),sort_keys=True))


def verify():
    plan=read(PLAN);proof=plan['proof']
    if time.time()>=proof['original_IO_deadline']:raise TimeoutError('ORIGINAL900S_REPAIR_IO_WINDOW')
    if proof.get('claims')not in ('SCPRA','SC'):raise ValueError('REPAIR_NO_DUPLICATE_VERIFY')
    git=read(OUT/'ACTUAL_GIT_VERIFICATION.json')
    if (git['commit']!=proof['commit']or len(git['rows'])!=len(plan['names'])
        or {r['path']for r in git['rows']}!=set(plan['names'])):raise ValueError('ACTUAL_GIT_MEMBER_SET')
    for row in git['rows']:
        if not row['matched']or row['actual_sha256']!=plan['all_input_sha'][row['path']]:raise ValueError('ACTUAL_GIT_SHA')
    actual=(OUT/'READBACK_ARCHIVE.bin').read_bytes();actual_index=(OUT/'READBACK_INDEX.json').read_bytes()
    if t.sha(actual)!=proof['archive_sha256']or t.sha(actual_index)!=proof['index_sha256']:raise ValueError('ACTUAL_REMOTE_WHOLE_OR_INDEX_SHA')
    index=json.loads(actual_index)
    for b in index['blocks']:
        raw=actual[b['offset']:b['offset']+b['bytes']]
        if len(raw)!=b['bytes']or t.sha(raw)!=b['sha256']:raise ValueError('ACTUAL_REMOTE_BLOCK_SHA')
    with tarfile.open(fileobj=io.BytesIO(actual),mode='r:gz')as tf:
        members=tf.getmembers()
        if len(members)!=plan['member_count']or {m.name for m in members}!=set(plan['all_input_sha']):raise ValueError('ACTUAL_REMOTE_MEMBER_SET')
        for m in members:
            if not m.isfile()or t.sha(tf.extractfile(m).read())!=plan['all_input_sha'][m.name]:raise ValueError('ACTUAL_REMOTE_MEMBER_SHA')
    release=read(OUT/'RELEASE_RESPONSE.json')
    proof.update(claims='SCPRAI',actual_remote_Git_blobs=len(git['rows']),release_id=release['id'],
        release_url=release['html_url'],actual_remote_archive_blocks=len(index['blocks']),actual_remote_members=len(members),
        every_actual_remote_Git_block_member_whole_index_SHA=True)
    plan['proof']=proof;put(PLAN,plan);handoff(proof)
    from experiments.v2334_four_lane_io.entry_support import Group
    group=Group()
    try:
        if (R/'runs/manual_four_lane_production').exists():raise ValueError('NO_CLEANUP_WHILE_PRODUCTION_ROOT_EXISTS')
        for row in plan['caches']:
            if ident(R/row['path'])!=row:raise ValueError('NEW_CACHE_IDENTITY_CHANGED')
        cache=HERE/'__pycache__';s=cache.stat()
        if [s.st_dev,s.st_ino]!=plan['cache_directory_identity']:raise ValueError('CACHE_DIRECTORY_CHANGED')
        transport=[plan['archive_identity'],plan['index_identity'],ident(OUT/'READBACK_ARCHIVE.bin'),ident(OUT/'READBACK_INDEX.json')]
        for row in transport:
            if row['sha256']not in (proof['archive_sha256'],proof['index_sha256']):raise ValueError('UNVERIFIED_TRANSPORT_COPY')
        for row in plan['caches']+transport:
            p=R/row['path']
            if ident(p)!=row:raise ValueError('SHA_SIZE_MTIME_DEVICE_INODE_CHANGED')
            p.unlink()
        if not any(cache.iterdir()):cache.rmdir()
        for directory in (HERE,OUT):
            fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
    finally:group.close()
    proof.update(claims='SCPRAID',closed_unix=time.time(),exact_new_cache_files_deleted=len(plan['caches']),
        exact_transport_copies_deleted=len(transport),reclaimed_allocated_file_bytes=sum(x['allocated']for x in plan['caches']+transport),
        new_global_credit=0,REVIEW_exact=True,two_locks_idle=True,late_checkpoint_LOCAL_not_recursive=True)
    plan['proof']=proof;put(PLAN,plan);handoff(proof)
    current=read(R/'CURRENT_EXPERIMENT.json');current[KEY].update(publication='REMOTE_VERIFIED',remote_closure=proof,latest_checkpoint_unix=time.time())
    current['manual_four_lane_production_owner']['cache_cleanup_in_new_repair_scope']=dict(commit=proof['commit'],release_id=proof['release_id'],cache_files=len(plan['caches']),new_global_credit=0)
    put(R/'CURRENT_EXPERIMENT.json',current)
    with (R/'RESEARCH_STATUS.md').open('a')as f:
        f.write('\nAUDIT CLOCK AND SCCR PRODUCER REPAIR REMOTE CLOSED: Git'+proof['commit']+'/Release'+str(proof['release_id'])+' actual'+str(len(git['rows']))+'Gitblobs/'+str(len(members))+'members/block-member-whole-indexSHA verified. Exact'+str(len(plan['caches']))+'new inactive bytecode and4transportcopies deleted after byte readback; no old raw/currentinput/anchor deletion or global credit.18clock-predicate rows/whole-source AST erasure and2producer-pin expressions only.0algorithm/formal48/Source-model-native-replay-scientific-audit. All120/20/new8 unchanged; source/runtime/bootstrap/fairinformation/PRIEST remain unqualified. Terminal CURRENT/H/research local; no recursive seal.\n');f.flush();os.fsync(f.fileno())
    print(json.dumps(proof,sort_keys=True))


if __name__=='__main__':
    import sys
    if os.sched_getaffinity(0)!={5}:raise ValueError('CPU5_LOCAL_IO_ONLY')
    if sys.argv[1:]==['prepare']:prepare()
    elif sys.argv[1:]==['verify']:verify()
    else:raise ValueError('PREPARE_OR_VERIFY_EXACT_ARGUMENT')
