"""Publish this new partial owner join once; verify and clean only new .pyc."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tarfile
import time
import urllib.parse
from experiments.manual_four_lane import publish as transport

R=transport.R
HERE=Path(__file__).resolve().parent
CURRENT=R/'CURRENT_EXPERIMENT.json'
H=R/'runs/v2152_weekend_research_program/LATEST_HANDOFF.md'
RESEARCH=R/'RESEARCH_STATUS.md'
KEY='manual_four_lane_production_owner'
TAG='phase-manual-owner-source-join-correction-20261129'
ARCHIVE='PARTIAL_OWNER_SOURCE_AND_CORRECTION.tar.gz'
INDEX='PARTIAL_OWNER_SOURCE_AND_CORRECTION.INDEX.json'
PARENT='537302f1cfc3a78193fb04f5a2e438c8424b9132'


def ident(path):
    p=Path(path);s=p.lstat()
    if not stat.S_ISREG(s.st_mode)or s.st_nlink!=1:raise ValueError('EXACT_NEW_REGULAR_CACHE_REQUIRED')
    b=p.read_bytes();t=p.lstat()
    fields=lambda v:(v.st_size,v.st_blocks,v.st_dev,v.st_ino,v.st_mtime_ns,v.st_nlink)
    if fields(s)!=fields(t):raise ValueError('CACHE_CHANGED_DURING_HASH')
    return dict(path=str(p.relative_to(R)),bytes=s.st_size,allocated=s.st_blocks*512,
        device=s.st_dev,inode=s.st_ino,mtime_ns=s.st_mtime_ns,nlink=s.st_nlink,sha256=transport.sha(b))


def main():
    if os.sched_getaffinity(0)!={5}:raise ValueError('CPU5_PUBLICATION_ONLY')
    current=json.loads(CURRENT.read_bytes());record=current[KEY]
    if record.get('publication')!='LOCAL_PENDING_NEW_SCOPE_PUBLICATION':raise ValueError('NO_DUPLICATE_OWNER_PUBLICATION')
    run=transport.run;api=transport.api;sha=transport.sha
    if run(['git','diff','--cached','--name-only']).stdout.strip():raise ValueError('FOREIGN_STAGED_INDEX')
    if run(['git','rev-parse','HEAD']).stdout.decode().strip()!=PARENT:raise ValueError('PARENT_CHANGED')
    absent=run([str(transport.GH),'release','view',TAG,'--repo',transport.REPO,'--json','id,assets'],check=False)
    if absent.returncode==0 or b'release not found'not in absent.stderr:raise ValueError('NEW_RELEASE_ABSENCE_NOT_CONFIRMED')
    if (R/'runs/manual_four_lane_production').exists():raise ValueError('NO_EXPECTED_PRODUCTION_ROOT')
    from experiments.v2334_four_lane_io.entry_support import Group
    group=Group();group.close()
    # No old release query/reseal and no parent raw-input copy. The only extra
    # members are new local stale caches and the failed-source engineering record.
    cache=HERE/'__pycache__'
    caches=[ident(p)for p in sorted(cache.glob('*.pyc'))]if cache.exists()else[]
    cache_devino=(cache.stat().st_dev,cache.stat().st_ino)if cache.exists()else None
    for row in caches:
        if run(['git','ls-files','--',row['path']]).stdout.strip():raise ValueError('TRACKED_CACHE_NOT_ELIGIBLE')
    started=time.time()
    proof=dict(scope='NEW_PARTIAL_OWNER_SOURCE_JOIN_AND_SURROGATE_CORRECTION',claims='',
        original_IO_start=started,original_IO_deadline=started+900,algorithm_starts=0,
        formal48=0,new_Source_runtime_optimizer_once=0,temporary_disk_transport_copies=0,
        new_global_credit=0,late_checkpoint_LOCAL_not_recursive=True)
    record.update(publication='PUBLISHING_ONCE',original_IO_start=started,original_IO_deadline=started+900,
        new_cache_cleanup_candidates=caches)
    # Replace the shallow stale candidate inventory with current source bytes.
    # This remains explicitly incomplete, not SOURCE_FREEZE or a passed gate.
    rows=[]
    for p in sorted(HERE.glob('*.py')):
        b=p.read_bytes();rows.append(dict(path=str(p.relative_to(R)),bytes=len(b),sha256=sha(b),
            role='REJECTED_NOT_PRIEST'if p.name in ('priest_orientation.py','check_priest_orientation.py')else'SOURCE_CANDIDATE_ONLY'))
    candidate=dict(scope='CURRENT_PARTIAL_OWNER_SOURCE_CANDIDATE_NOT_AUTHORITY',files=rows,
        authority=False,complete_runtime_closure=False,all_scientific_gates_qualified=False,
        actual_source_recovery=False,original_702_and_5_inventory_not_reverified_for_new_admission=True,
        PRIEST_author_applicability=False,algorithm_starts=0,formal48=0)
    manifest=HERE/'SOURCE_CANDIDATE_MANIFEST.json';transport.atomic(manifest,transport.encoded(candidate))
    record['source_candidate_manifest']=dict(path=str(manifest.relative_to(R)),bytes=manifest.stat().st_size,
        sha256=sha(manifest.read_bytes()),authority=False,complete_runtime_closure=False)
    record['source_actual_allocated']=sum(p.lstat().st_blocks*512 for p in [HERE,*HERE.rglob('*')])
    if record['source_actual_allocated']>393216:raise ValueError('COMBINED393216_PRECHARGE_EXCEEDED')
    transport.atomic(CURRENT,transport.encoded(current));transport.handoff(proof)
    changed=run(['git','diff','--name-only','HEAD','--',str(HERE.relative_to(R))]).stdout.decode().splitlines()
    untracked=run(['git','ls-files','--others','--exclude-standard','--',str(HERE.relative_to(R))]).stdout.decode().splitlines()
    names=sorted(set(changed+untracked+['CURRENT_EXPERIMENT.json','RESEARCH_STATUS.md',str(H.relative_to(R))]))
    if any(Path(n).parent!=HERE.relative_to(R)and n not in ('CURRENT_EXPERIMENT.json','RESEARCH_STATUS.md',str(H.relative_to(R)))for n in names):
        raise ValueError('PUBLICATION_SELECTED_SCOPE_NOT_EXACT')
    members={n:(R/n).read_bytes()for n in names}
    for row in caches:members[row['path']]=(R/row['path']).read_bytes()
    members['RESULTS/NEW_CACHE_EXACT_CLEANUP_CANDIDATES.json']=transport.encoded(caches)
    members['RESULTS/DENOMINATORS_AND_REMAINING.json']=transport.encoded({
        n:record[n]for n in ('state','remaining','algorithm_starts','formal48','common120','mechanism20','new8','rejected_PRIEST_surrogate')})
    transport.ARCHIVE=ARCHIVE
    archive,index=transport.package(members)
    proof.update(archive_sha256=sha(archive),index_sha256=sha(index),release_members=len(members))
    run(['git','add','-f','--',*names])
    if set(run(['git','diff','--cached','--name-only']).stdout.decode().splitlines())!=set(names):raise ValueError('INDEX_MISMATCH')
    run(['git','commit','-m','Correct rejected PRIEST surrogate and join full owner source by exact path'])
    commit=run(['git','rev-parse','HEAD']).stdout.decode().strip()
    proof.update(commit=commit,parent=PARENT,claims='SC');transport.handoff(proof)
    branch=run(['git','symbolic-ref','--short','HEAD']).stdout.decode().strip()
    run(['git','push','origin','HEAD:refs/heads/'+branch],timeout=30)
    proof['claims']='SCP';transport.handoff(proof)
    remote=run(['git','ls-remote','--heads','origin','refs/heads/'+branch],timeout=5).stdout.decode().split()
    if not remote or remote[0]!=commit:raise ValueError('EXACT_REMOTE_REF_NOT_OBSERVED')
    failures=[]
    import base64
    for name in names:
        oid=run(['git','rev-parse',commit+':'+name]).stdout.decode().strip()
        blob=transport.readonly(lambda:api('repos/'+transport.REPO+'/git/blobs/'+oid),failures)
        raw=base64.b64decode(blob['content'])
        if raw!=members[name]or blob['size']!=len(raw):raise ValueError('ACTUAL_GIT_BLOB_BYTES:'+name)
    proof.update(actual_remote_Git_blobs=len(names),remote_ref_exact=True);transport.handoff(proof)
    if time.time()>=started+900:raise TimeoutError('ORIGINAL900S')
    release=api('repos/'+transport.REPO+'/releases',value=dict(tag_name=TAG,target_commitish=commit,
        name='Partial original owner source join and PRIEST correction',draft=False,prerelease=False,
        body='Withdraws the invalid finite-grid PRIEST surrogate. Full source/driver integration remains unqualified. Actual algorithms 0, formal tasks 0/48; no source/model/runtime/optimizer qualification executed.'))
    proof.update(release_id=release['id'],release_url=release['html_url'],claims='SCPR');transport.handoff(proof)
    token=run([str(transport.GH),'auth','token']).stdout.decode().strip()
    assets=[]
    for name,raw in ((ARCHIVE,archive),(INDEX,index)):
        url=release['upload_url'].split('{',1)[0]+'?name='+urllib.parse.quote(name)
        try:asset=json.loads(transport.curl(url,token,raw=raw))
        except BaseException:
            rows=api('repos/'+transport.REPO+'/releases/'+str(release['id'])+'/assets')
            same=[a for a in rows if a['name']==name and a['size']==len(raw)]
            if len(same)!=1:raise
            asset=same[0]
        if asset['name']!=name or asset['size']!=len(raw):raise ValueError('UPLOAD_ASSET_IDENTITY')
        assets.append(dict(name=name,id=asset['id'],bytes=len(raw),sha256=sha(raw)))
    proof.update(assets=assets,claims='SCPRA');transport.handoff(proof)
    returned=[]
    for asset in assets:
        url='https://api.github.com/repos/'+transport.REPO+'/releases/assets/'+str(asset['id'])
        raw=transport.readonly(lambda:transport.curl(url,token),failures)
        if len(raw)!=asset['bytes']or sha(raw)!=asset['sha256']:raise ValueError('ACTUAL_ASSET_BYTES')
        returned.append(raw)
    actual,actual_index=returned
    if actual_index!=index:raise ValueError('ACTUAL_INDEX')
    idx=json.loads(actual_index)
    for block in idx['blocks']:
        raw=actual[block['offset']:block['offset']+block['bytes']]
        if sha(raw)!=block['sha256']:raise ValueError('ACTUAL_BLOCK_SHA')
    with tarfile.open(fileobj=io.BytesIO(actual),mode='r:gz')as tf:
        rows=tf.getmembers()
        if len(rows)!=len(members)or {r.name for r in rows}!=set(members):raise ValueError('ACTUAL_MEMBER_SET')
        for row in rows:
            if not row.isfile()or tf.extractfile(row).read()!=members[row.name]:raise ValueError('ACTUAL_MEMBER_BYTES')
    proof.update(claims='SCPRAI',actual_remote_archive_blocks=len(idx['blocks']),
        all_actual_Git_blob_block_member_whole_index_SHA=True,readonly_failures=failures)
    transport.handoff(proof)
    if time.time()>=started+900:raise TimeoutError('NO_CACHE_DELETE_AFTER_ORIGINAL_IO_WINDOW')
    group=Group()
    try:
        if (R/'runs/manual_four_lane_production').exists():raise ValueError('PRODUCTION_ROOT_NOW_EXISTS_NO_CLEANUP')
        # Every candidate is new untracked inactive bytecode, absent from the
        # declared source manifest. Exact bytecode members were read above.
        for row in caches:
            if ident(R/row['path'])!=row:raise ValueError('CACHE_IDENTITY_CHANGED_NO_CLEANUP')
        cleaned=[]
        for row in caches:
            p=R/row['path']
            if ident(p)!=row:raise ValueError('CACHE_IDENTITY_CHANGED_BEFORE_UNLINK')
            p.unlink();cleaned.append(row)
        if cache_devino is not None:
            st=cache.stat()
            if (st.st_dev,st.st_ino)!=cache_devino:raise ValueError('CACHE_DIRECTORY_CHANGED')
            if not any(cache.iterdir()):cache.rmdir()
        fd=os.open(HERE,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    finally:group.close()
    proof.update(claims='SCPRAID',closed_unix=time.time(),exact_new_caches_deleted=len(cleaned),
        reclaimed_cache_file_allocated_bytes=sum(x['allocated']for x in cleaned),
        REVIEW_exact=True,two_locks_idle=True,new_global_credit=0)
    transport.handoff(proof)
    current=json.loads(CURRENT.read_bytes());current[KEY].update(publication='REMOTE_VERIFIED',
        remote_closure=proof,latest_checkpoint_unix=time.time(),late_checkpoint_LOCAL_not_recursive=True)
    transport.atomic(CURRENT,transport.encoded(current))
    with RESEARCH.open('a')as f:
        f.write('\nMANUAL OWNER JOIN CORRECTION REMOTE CLOSED: Git'+commit+'/Release'+str(release['id'])+
            ' actual'+str(len(names))+'Gitblobs/'+str(len(members))+'members/block-member-whole-index byteSHA verified. Rejected fake PRIEST remains quarantined; actual qualified algorithms0/formal48=0. Partial original driver/entry/source join only. Exact new inactive bytecode caches'+str(len(cleaned))+' deleted after remote byte verification, allocated file bytes'+str(sum(x['allocated']for x in cleaned))+'; no globalcredit, no old raw/anchor/currentinput touched. Late CURRENT/H/research LOCAL, no recursive reseal.\n')
        f.flush();os.fsync(f.fileno())
    print(json.dumps(proof,sort_keys=True))


if __name__=='__main__':main()
