"""Complete partial Release uploads in the original window from exact local bytes."""
import base64
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import time

from experiments.manual_dec01_memory import night
from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.publish_initializer_inputs import enc,save,signature
from experiments.v2334_four_lane_io.entry_support import Group

R=night.R
REPO='repos/'+transport.REPO
PART=4*1024**2


def run(out, proof_path):
    assert os.sched_getaffinity(0)=={5} and not proof_path.exists()
    Group().close()
    once=night.read(out/'PUBLICATION_ONCE.json')
    meta=night.read(out/'RELEASE_RESPONSE.json')
    archive_path=out/'ROUND.tar.gz'
    index_path=out/'ROUND.INDEX.json'
    archive,index=archive_path.read_bytes(),index_path.read_bytes()
    local={p:signature(p) for p in (archive_path,index_path)}
    manifest=json.loads(index)
    assert manifest['sha256']==transport.sha(archive) and manifest['bytes']==len(archive)
    def clock():
        if time.time()>=once['deadline_unix']:
            raise TimeoutError('Original publication window closed')
    def api(route):
        sep='&' if '?' in route else '?'
        clock()
        return transport.readonly(lambda:transport.api(route+sep+'phase_read='+str(time.time_ns())),[])
    assert api(REPO+'/git/commits/'+meta['commit'])['parents'][0]['sha']==once['parent']
    repo=api(REPO+'/releases/'+str(meta['id']))
    assert repo['tag_name']==meta['tag']==once['tag'] and repo['target_commitish']==meta['commit']
    token=transport.run([str(transport.GH),'auth','token']).stdout.decode().strip()

    def git_blob(name):
        clock()
        file=R/name
        expected=os.readlink(file).encode() if file.is_symlink() else file.read_bytes()
        oid=transport.run(['git','rev-parse',meta['commit']+':'+name]).stdout.decode().strip()
        remote=api(REPO+'/git/blobs/'+oid)
        assert remote['encoding']=='base64' and base64.b64decode(remote['content'])==expected
        return dict(path=name,oid=oid,bytes=len(expected),sha256=transport.sha(expected))

    def find(name, rows):
        matches=[a for a in rows if a['name']==name]
        if not matches:return None
        row,=matches
        return row

    def transfer(spec):
        name, raw=spec
        clock()
        item=find(name,repo['assets'])
        for attempt in range(3):
            if item is not None and item['state']=='uploaded':break
            assert item is None,('PART_UPLOAD_STATUS',name,item['state'])
            try:
                item=json.loads(transport.curl(repo['upload_url'].split('{',1)[0]+'?name='+name,token,raw=raw))
            except RuntimeError:
                item=find(name,api(REPO+'/releases/'+str(meta['id'])+'/assets?per_page=100'))
        assert item is not None and item['state']=='uploaded' and item['size']==len(raw), ('PART_SIZE',name)
        url='https://api.github.com/'+REPO+'/releases/assets/'+str(item['id'])
        def get():
            clock()
            data=transport.curl(url+'?phase_read='+str(time.time_ns()),token)
            if data!=raw:raise ValueError('ACTUAL_REMOTE_ASSET_BYTES:'+name)
            return data
        readback=transport.readonly(get,[])
        return dict(name=name,id=item['id'],bytes=len(raw),sha256=transport.sha(readback)),readback

    names=transport.run(['git','diff-tree','--no-commit-id','--name-only','-r',meta['commit']]).stdout.decode().splitlines()
    specs=[(f'ROUND.tar.gz.part{i:02d}',archive[p:p+PART]) for i,p in enumerate(range(0,len(archive),PART))]
    with ThreadPoolExecutor(max_workers=3) as workers:
        git_rows=list(workers.map(git_blob,names))
        confirmations=list(workers.map(transfer,[*specs,('ROUND.INDEX.json',index)]))
    full=b''.join(data for row,data in confirmations[:-1])
    verified_index=confirmations[-1][1]
    assert full==archive and verified_index==index
    for row in manifest['blocks']:
        data=full[row['offset']:row['offset']+row['bytes']]
        assert len(data)==row['bytes'] and transport.sha(data)==row['sha256']
    members={v['name']:v for v in manifest['members']}
    with tarfile.open(fileobj=io.BytesIO(full),mode='r:gz') as tf:
        assert len(tf.getmembers())==len(members) and set(tf.getnames())==members.keys()
        for item in tf:
            raw=tf.extractfile(item).read()
            row=members[item.name]
            assert item.isfile() and len(raw)==row['bytes'] and transport.sha(raw)==row['sha256']
            if item.name=='RESULTS/ROUND_SUMMARY.json':
                summary=json.loads(raw)
            else:
                assert (R/item.name).read_bytes()==raw
    part_rows=[dict(row,offset=i*PART) for i,(row,_) in enumerate(confirmations[:-1])]
    ix=confirmations[-1][0]
    mapping=enc(dict(archive='ROUND.tar.gz',bytes=len(full),sha256=transport.sha(full),index=ix,ordered_parts=part_rows))
    map_receipt,_=transfer(('ROUND.PARTS.json',mapping))
    for name,raw in specs:
        for prefix in ('','READBACK_'):
            p=out/'PART_RECOVERY'/(prefix+name)
            if p.is_file() and p.read_bytes()==raw:local[p]=signature(p)
    clock()
    group=Group()
    try:
        assert all(signature(path)==expected for path,expected in local.items())
        save(out/'ACTUAL_GIT_READBACK.json',enc(git_rows))
        save(out/'VERIFIED_CLEANUP_IDENTITIES.json',enc(list(local.values())))
        for path in local:path.unlink()
        proof=dict(commit=meta['commit'],release_id=repo['id'],release_url=repo['html_url'],
            all_actual_Git_block_member_whole_index_SHA=True,original_IO_started=once['started_unix'],
            original_IO_deadline=once['deadline_unix'],closed_unix=time.time(),snapshot_sha256=summary['snapshot_sha256'],
            actual_remote_Git_blobs=len(git_rows),members=len(members),blocks=len(manifest['blocks']),
            archive_sha256=manifest['sha256'],index_sha256=transport.sha(index),
            assets=[*part_rows,ix,map_receipt],part_map_asset=map_receipt,REVIEW_exact=True,two_locks_idle=True,
            exact_copies_deleted=len(local),reclaimed_allocated_bytes=sum(v['allocated'] for v in local.values()),
            new_global_credit=0,same_window_part_recovery=True)
        save(out/'REMOTE_CLOSURE.json',enc(proof))
        save(proof_path,enc(proof))
    finally:group.close()
    return proof


if __name__=='__main__':
    p=Path(sys.argv[1]).absolute()
    result=run(p/'formal_sync',p/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json')
    print(result['release_id'],result['members'],result['reclaimed_allocated_bytes'])
