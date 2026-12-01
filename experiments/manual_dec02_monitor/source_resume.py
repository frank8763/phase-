"""Resume a committed Phase source publication after a transient Git-blob read error."""
import base64
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import tarfile
import time

from experiments.manual_dec01_memory import night
from experiments.manual_four_lane import publish as ioapi
from experiments.manual_four_lane.publish_initializer_inputs import enc,save
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.v2334_four_lane_io.entry_support import Group

R=night.R
ROOT=R/'runs'/night.ROOTS['PRIEST']
OUT=ROOT.with_name(ROOT.name+'_source_sync')
COMMIT='67fd9aba'
API='repos/'+ioapi.REPO


def run(root=ROOT, commit_ref=COMMIT):
    ROOT = root
    OUT = root.with_name(root.name+'_source_sync')
    assert os.sched_getaffinity(0)=={5} and not (ROOT/'ACTUAL_INPUT_RECOVERY.json').exists()
    once=night.read(OUT/'PUBLICATION_ONCE.json')
    def clock():
        if time.time()>=once['deadline_unix']:
            raise TimeoutError('Original source publication window closed')
    failures=[]
    def get(fn):
        clock()
        return ioapi.readonly(fn,failures)
    commit=ioapi.run(['git','rev-parse',commit_ref]).stdout.decode().strip()
    assert ioapi.run(['git','rev-parse',commit+'^']).stdout.decode().strip()==once['parent']
    remote=get(lambda:ioapi.api(API+'/git/commits/'+commit))
    assert remote['sha']==commit and remote['parents'][0]['sha']==once['parent']
    index_path=ROOT/'FROZEN_SOURCE_INPUTS.json.gz'
    snap=load_snapshot(index_path)
    payload={}
    for name,h in snap['files'].items():
        b=(R/name).read_bytes()
        assert ioapi.sha(b)==h
        payload[name]=b
    for name,row in snap['aliases'].items():
        link=os.readlink(R/name)
        assert link==row['link'] and (R/name).resolve()==R/row['target']
        payload['SOURCE_ALIAS_TEXTS/'+name]=link.encode()
    names=ioapi.run(['git','diff-tree','--no-commit-id','--name-only','-r',commit]).stdout.decode().splitlines()
    def blob(name):
        local=R/name
        raw=os.readlink(local).encode() if local.is_symlink() else local.read_bytes()
        oid=ioapi.run(['git','rev-parse',commit+':'+name]).stdout.decode().strip()
        response=get(lambda:ioapi.api(API+'/git/blobs/'+oid+'?phase_read='+str(time.time_ns())))
        assert response['encoding']=='base64' and response['size']==len(raw) and base64.b64decode(response['content'])==raw
        return dict(path=name,oid=oid,bytes=len(raw),sha256=ioapi.sha(raw))
    with ThreadPoolExecutor(max_workers=3) as pool:
        git=list(pool.map(blob,names))
    for path in [*(R/name for name in names), *(p for p in root.rglob('*') if p.is_file())]:
        payload[str(path.relative_to(R))]=path.read_bytes()
    for path in (night.COHORT,night.REGISTRY,night.VERSIONS):
        payload[str(path.relative_to(R))]=path.read_bytes()
    payload['RESULTS/ROUND_SUMMARY.json']=enc(dict(snapshot_sha256=night.sha(index_path),source_qualified=False,
                                     actual_source_files=len(snap['files']),formal_starts=0,vehicle_steps=0))
    ioapi.ARCHIVE='ROUND.tar.gz'
    archive,index=ioapi.package(payload)
    token=ioapi.run([str(ioapi.GH),'auth','token']).stdout.decode().strip()
    meta=OUT/'RELEASE_RESPONSE.json'
    if not meta.exists():
        missing=ioapi.run([str(ioapi.GH),'api',API+'/releases/tags/'+once['tag']+'?t='+str(time.time_ns())],check=False)
        assert missing.returncode and json.loads(missing.stdout)['status']=='404'
        clock()
        response=ioapi.api(API+'/releases',value=dict(tag_name=once['tag'],target_commitish=commit,name=root.name+' frozen source',draft=False,prerelease=False,
              body='Repair of the original Git-blob readback, with no second commit or push.'))
        save(meta,enc(dict(id=response['id'],commit=commit,tag=once['tag'],url=response['html_url'])))
    meta=night.read(meta)
    release=get(lambda:ioapi.api(API+'/releases/'+str(meta['id'])+'?t='+str(time.time_ns())))
    assert release['target_commitish']==commit and release['tag_name']==once['tag']
    def transfer(spec):
        name,raw=spec
        clock()
        existing=[r for r in release['assets'] if r['name']==name]
        if existing:
            row,=existing
        else:
            try:
                row=json.loads(ioapi.curl(release['upload_url'].split('{',1)[0]+'?name='+name,token,raw=raw))
            except RuntimeError:
                listing=get(lambda:ioapi.api(API+'/releases/'+str(meta['id'])+'/assets?t='+str(time.time_ns())))
                matches=[r for r in listing if r['name']==name]
                if not matches:raise
                row,=matches
        assert row['state']=='uploaded' and row['size']==len(raw)
        remote=get(lambda:ioapi.curl('https://api.github.com/'+API+'/releases/assets/'+str(row['id'])+'?phase_read='+str(time.time_ns()),token))
        assert remote==raw
        return dict(name=name,id=row['id'],bytes=len(raw),sha256=ioapi.sha(raw)),remote
    block=4*1024**2
    specs=[(f'ROUND.tar.gz.part{i:02d}',archive[start:start+block]) for i,start in enumerate(range(0,len(archive),block))]
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(transfer,[*specs,('ROUND.INDEX.json',index)]))
    returned=b''.join(raw for _,raw in results[:-1])
    idx=json.loads(results[-1][1])
    assert ioapi.sha(returned)==idx['sha256'] and len(returned)==idx['bytes']
    for row in idx['blocks']:
        assert ioapi.sha(returned[row['offset']:row['offset']+row['bytes']])==row['sha256']
    members={r['name']:r for r in idx['members']}
    with tarfile.open(fileobj=io.BytesIO(returned),mode='r:gz') as t:
        rows=t.getmembers()
        assert len(rows)==len(payload)==len(members) and {r.name for r in rows}==set(payload)
        for row in rows:
            b=t.extractfile(row).read()
            assert row.isfile() and b==payload[row.name] and len(b)==members[row.name]['bytes'] and ioapi.sha(b)==members[row.name]['sha256']
    part_rows=[dict(row,offset=i*block) for i,(row,_) in enumerate(results[:-1])]
    index_row=results[-1][0]
    map_row,_=transfer(('ROUND.PARTS.json',enc(dict(archive='ROUND.tar.gz',bytes=len(archive),sha256=ioapi.sha(archive),index=index_row,ordered_parts=part_rows))))
    clock()
    preproof=dict(commit=commit,release_id=meta['id'],release_url=meta['url'],snapshot_sha256=night.sha(index_path),
            actual_remote_Git_blobs=len(git),actual_source_files=len(snap['files']),members=len(members),blocks=len(idx['blocks']),
            every_actual_remote_block_member_whole_index_SHA=True,all_actual_Git_block_member_whole_index_SHA=True,
            archive_sha256=ioapi.sha(returned),index_sha256=ioapi.sha(index),part_map_asset=map_row,assets=[*part_rows,index_row,map_row],
            original_IO_started=once['started_unix'],original_IO_deadline=once['deadline_unix'],verified_unix=time.time(),
            source_qualified=False,formal_starts=0,new_global_credit=0,exact_copies_deleted=0,transport_in_memory=True)
    save(OUT/'ACTUAL_GIT_READBACK.json',enc(git))
    save(OUT/'VERIFIED_ASSETS.json',enc(preproof))
    while True:
        clock()
        try:
            group=Group()
            break
        except BlockingIOError:
            time.sleep(.2)
    try:
        proof=dict(preproof,closed_unix=time.time(),two_locks_idle=True,REVIEW_exact=True)
        save(OUT/'REMOTE_CLOSURE.json',enc(proof))
        save(ROOT/'ACTUAL_INPUT_RECOVERY.json',enc(proof))
    finally:group.close()
    print(meta)


if __name__=='__main__':
    import sys
    if sys.argv[1:]:
        run(R/'runs'/night.ROOTS[sys.argv[1]],sys.argv[2])
    else:
        run()
