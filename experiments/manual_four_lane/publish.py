"""Publish this implementation once; actual remote bytes, RAM transport only.

This closes an implementation record, never grants experimental authority.
No old Release is queried or changed. No source/model qualification is run.
"""
import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time
import urllib.parse

R = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
GH = R/'tools/phase_storage_20261107/vendor/gh'
REPO = 'frank8763/phase-'
TAG = 'phase-manual-four-lane-integration-20261129'
H = R/'runs/v2152_weekend_research_program/LATEST_HANDOFF.md'
CURRENT = R/'CURRENT_EXPERIMENT.json'
RESEARCH = R/'RESEARCH_STATUS.md'
KEY = 'manual_four_lane_integration'
ARCHIVE = 'MANUAL_FOUR_LANE_IMPLEMENTATION.tar.gz'
INDEX = 'MANUAL_FOUR_LANE_IMPLEMENTATION.INDEX.json'


def sha(raw):return hashlib.sha256(raw).hexdigest()
def encoded(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()


def run(args, *, data=None, timeout=30, check=True, pass_fds=()):
    p = subprocess.run(args,cwd=R,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                       timeout=timeout,pass_fds=pass_fds)
    if check and p.returncode:
        # Commands never contain credentials. Network errors are retained.
        raise RuntimeError(dict(command=args[:3],returncode=p.returncode,
                                stderr=p.stderr.decode(errors='replace')[:2000]))
    return p


def atomic(path, raw):
    tmp = path.with_name(path.name+'.tmp')
    with tmp.open('wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    tmp.replace(path)


def handoff(record):
    raw = b'# Manual four-lane implementation publication\n\n'+encoded(record)
    if len(raw)>4096:
        raise ValueError('EXISTING_HANDOFF_BLOCK_ONLY')
    # S2152+S2181 is full. Reuse the existing 4 KiB handoff allocation;
    # creating a sibling atomic .tmp would transiently exceed that ceiling.
    before=H.stat().st_blocks*512
    with H.open('wb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    if H.stat().st_blocks*512>before:
        raise ValueError('HANDOFF_ALLOCATION_GREW')


def api(route, *, value=None):
    args=[str(GH),'api',route]
    data=None
    if value is not None:
        args+=['--method','POST','--input','-']
        data=encoded(value)
    return json.loads(run(args,data=data,timeout=40).stdout)


def readonly(fn, failures):
    for attempt in range(3):
        try:return fn()
        except BaseException as error:
            failures.append(dict(attempt=attempt+1,error=repr(error)[:2000]))
    raise RuntimeError('BOUNDED_READONLY_REMOTE_RECOVERY_FAILED')


def curl(url, token, *, raw=None):
    fd=None
    args=['curl','--fail-with-body','--silent','--show-error','--location',
          '--max-time','60','--config','-','--url',url]
    config=('header = '+json.dumps('Authorization: Bearer '+token)+'\n')
    if raw is None:
        args+=['--header','Accept: application/octet-stream']
    else:
        fd=os.memfd_create('phase-manual-upload',os.MFD_CLOEXEC)
        view=memoryview(raw)
        while view:
            n=os.write(fd,view);view=view[n:]
        os.lseek(fd,0,os.SEEK_SET)
        args+=['--request','POST','--header','Accept: application/vnd.github+json',
               '--header','Content-Type: application/octet-stream',
               '--header','Content-Length: '+str(len(raw)),
               '--data-binary','@/proc/self/fd/'+str(fd)]
    try:
        return run(args,data=config.encode(),timeout=65,pass_fds=()if fd is None else(fd,)).stdout
    finally:
        if fd is not None:os.close(fd)


def package(members):
    buffer=io.BytesIO()
    with gzip.GzipFile(fileobj=buffer,mode='wb',mtime=0) as gz:
        with tarfile.open(fileobj=gz,mode='w') as tf:
            for name,raw in sorted(members.items()):
                info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o644;info.mtime=0
                tf.addfile(info,io.BytesIO(raw))
    archive=buffer.getvalue()
    block=1024**2
    index=encoded(dict(schema=1,archive=ARCHIVE,bytes=len(archive),sha256=sha(archive),
        members=[dict(name=n,bytes=len(b),sha256=sha(b))for n,b in sorted(members.items())],
        blocks=[dict(offset=i,bytes=len(archive[i:i+block]),sha256=sha(archive[i:i+block]))
                for i in range(0,len(archive),block)]))
    return archive,index


def main():
    if os.sched_getaffinity(0)!={5}:
        raise ValueError('PUBLICATION_IO_CPU5_REQUIRED')
    current=json.loads(CURRENT.read_bytes());record=current[KEY]
    if record['publication']!='LOCAL_PENDING_NEW_SCOPE_PUBLICATION':
        raise ValueError('NO_DUPLICATE_PUBLICATION')
    if run(['git','diff','--cached','--name-only']).stdout.strip():
        raise ValueError('FOREIGN_STAGED_INDEX_REQUIRES_RECONCILIATION')
    original_parent=run(['git','rev-parse','HEAD']).stdout.decode().strip()
    if original_parent!='0bffc6eea859b3455283388f4e0241306542ae73':
        raise ValueError('PUBLICATION_HEAD_CHANGED')
    initial=run([str(GH),'release','view',TAG,'--repo',REPO,'--json','id,assets'],check=False)
    if initial.returncode==0 or b'release not found'not in initial.stderr:
        raise ValueError('NEW_RELEASE_ABSENCE_NOT_CONFIRMED')
    started=time.time()
    proof=dict(scope='NEW_MANUAL_FOUR_LANE_IMPLEMENTATION_ONLY',claims='',
               original_IO_start=started,original_IO_deadline=started+900,
               algorithm_starts=0,formal48=0,temporary_disk_transport_copies=0,new_global_credit=0)
    record['publication']='PUBLISHING_ONCE'
    record['original_IO_start']=started
    record['original_IO_deadline']=started+900
    files=[p for p in sorted(HERE.iterdir())if p.is_file()]
    own_allocated=sum(p.lstat().st_blocks*512 for p in [HERE,*files])
    if own_allocated>record['source_precharge_bytes']:
        raise ValueError('IMPLEMENTATION_PRECHARGE_EXCEEDED')
    record['source_actual_allocated']=own_allocated
    record['source_files']={str(p.relative_to(R)):dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes()))for p in files}
    atomic(CURRENT,encoded(current));handoff(proof)
    selected=[*files,CURRENT,RESEARCH,H]
    names=[str(p.relative_to(R))for p in selected]
    members={str(p.relative_to(R)):p.read_bytes()for p in selected}
    members['RESULTS/IMPLEMENTATION_CHECKS.json']=encoded(record['checks'])
    members['RESULTS/EXPLICIT_REMAINING_AND_DENOMINATORS.json']=encoded({
        n:record[n]for n in ('state','remaining','algorithm_starts','formal48','common120','mechanism20','new8')})
    archive,index=package(members)
    proof.update(archive_sha256=sha(archive),index_sha256=sha(index),release_members=len(members))
    run(['git','add','-f','--',*names])
    staged=run(['git','diff','--cached','--name-only']).stdout.decode().splitlines()
    if set(staged)!=set(names):raise ValueError('EXPLICIT_PUBLICATION_INDEX_MISMATCH')
    run(['git','commit','-m','Integrate common manual method loop, lossless peer logs and audit source'],timeout=30)
    commit=run(['git','rev-parse','HEAD']).stdout.decode().strip()
    proof.update(commit=commit,parent=original_parent,claims='SC');handoff(proof)
    branch=run(['git','symbolic-ref','--short','HEAD']).stdout.decode().strip()
    # Exactly one 30-second push and one five-second remote-ref query.
    run(['git','push','origin','HEAD:refs/heads/'+branch],timeout=30)
    proof['claims']='SCP';handoff(proof)
    ref=run(['git','ls-remote','--heads','origin','refs/heads/'+branch],timeout=5).stdout.decode().split()
    if not ref or ref[0]!=commit:raise ValueError('ACTUAL_REMOTE_REF_NOT_EXACT')
    proof['remote_ref_exact']=True
    failures=[]
    for name in names:
        oid=run(['git','rev-parse',commit+':'+name]).stdout.decode().strip()
        value=readonly(lambda:api('repos/'+REPO+'/git/blobs/'+oid),failures)
        raw=base64.b64decode(value['content'])
        expected=members[name]
        if value['encoding']!='base64'or value['size']!=len(expected)or raw!=expected:
            raise ValueError('ACTUAL_GIT_BLOB_BYTES_CHANGED:'+name)
    proof['actual_remote_Git_blobs']=len(names);handoff(proof)
    if time.time()>=proof['original_IO_deadline']:raise TimeoutError('ORIGINAL_PUBLICATION_WINDOW')
    release=api('repos/'+REPO+'/releases',value=dict(tag_name=TAG,target_commitish=commit,
        name='Manual four-lane integration implementation',draft=False,prerelease=False,
        body='Implementation and software/OS checks. Actual algorithm starts 0; formal tasks 0/48. Production owner/source and applicable PRIEST solver remain incomplete.'))
    proof.update(release_id=release['id'],release_url=release['html_url'],claims='SCPR');handoff(proof)
    token=run([str(GH),'auth','token']).stdout.decode().strip()
    assets=[]
    for name,raw in ((ARCHIVE,archive),(INDEX,index)):
        upload=release['upload_url'].split('{',1)[0]+'?name='+urllib.parse.quote(name)
        try:asset=json.loads(curl(upload,token,raw=raw))
        except BaseException:
            # A lost response is not permission to send a duplicate upload.
            rows=api('repos/'+REPO+'/releases/'+str(release['id'])+'/assets')
            candidates=[a for a in rows if a['name']==name and a['size']==len(raw)]
            if len(candidates)!=1:raise
            asset=candidates[0]
        if asset['name']!=name or asset['size']!=len(raw):raise ValueError('RELEASE_ASSET_IDENTITY')
        assets.append(dict(name=name,id=asset['id'],bytes=len(raw),sha256=sha(raw)))
    proof.update(assets=assets,claims='SCPRA');handoff(proof)
    returned=[]
    for asset in assets:
        url='https://api.github.com/repos/'+REPO+'/releases/assets/'+str(asset['id'])
        raw=readonly(lambda:curl(url,token),failures)
        if len(raw)!=asset['bytes']or sha(raw)!=asset['sha256']:
            raise ValueError('ACTUAL_ASSET_SHA_OR_SIZE')
        returned.append(raw)
    actual_archive,actual_index=returned
    if actual_index!=index:raise ValueError('ACTUAL_INDEX_BYTES')
    parsed=json.loads(actual_index)
    for block in parsed['blocks']:
        raw=actual_archive[block['offset']:block['offset']+block['bytes']]
        if len(raw)!=block['bytes']or sha(raw)!=block['sha256']:raise ValueError('ACTUAL_BLOCK_SHA')
    with tarfile.open(fileobj=io.BytesIO(actual_archive),mode='r:gz')as tf:
        rows=tf.getmembers()
        if {r.name for r in rows}!=set(members)or len(rows)!=len(members):raise ValueError('ACTUAL_MEMBER_SET')
        for row in rows:
            if not row.isfile():raise ValueError('ACTUAL_MEMBER_NOT_REGULAR')
            raw=tf.extractfile(row).read()
            if raw!=members[row.name]:raise ValueError('ACTUAL_MEMBER_BYTES:'+row.name)
    if time.time()>=proof['original_IO_deadline']:raise TimeoutError('ORIGINAL_PUBLICATION_WINDOW')
    proof.update(claims='SCPRAI',closed_unix=time.time(),actual_remote_archive_blocks=len(parsed['blocks']),
                 all_actual_Git_blob_block_member_whole_index_SHA=True,readonly_failures=failures,
                 eligible_cleanup_bytes=0,late_checkpoint_LOCAL_not_recursive=True)
    # RAM buffers/memfds are gone after exit; no disk archive/index to unlink.
    from experiments.v2334_four_lane_io.entry_support import Group
    group=Group();group.close()
    proof.update(REVIEW_exact=True,two_locks_idle=True,automation_remains_deleted=True)
    handoff(proof)
    current=json.loads(CURRENT.read_bytes());record=current[KEY]
    record.update(publication='REMOTE_VERIFIED',remote_closure=proof,
                  latest_checkpoint_unix=time.time(),algorithm_starts=0,formal48=0)
    atomic(CURRENT,encoded(current))
    with RESEARCH.open('a')as f:
        f.write('\nMANUAL FOUR-LANE IMPLEMENTATION REMOTE CLOSED: Git'+commit+
                '/Release'+str(release['id'])+' actual'+str(len(names))+'Gitblobs/'+str(len(members))+
                'members/all block-member-whole-index bytes SHA verified. Common loop/actual adapter source/logging/recurrent and console audit source; production owner/source/scientific prerequisites incomplete, PRIEST applicable solver absent.0algorithm/model/native/replay/scientific-audit/formal48; all historical denominators unchanged. RAM transport/no disk duplicate/no cleanup credit/all anchors retained. Late CURRENT/H/research LOCAL, no recursive reseal.\n')
        f.flush();os.fsync(f.fileno())
    print(json.dumps(proof,sort_keys=True))


if __name__=='__main__':main()
