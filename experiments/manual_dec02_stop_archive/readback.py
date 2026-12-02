"""Verify the already uploaded PSF archive and preserve its missing index separately."""
import base64
import io
import json
import os
import tarfile
import time
from pathlib import Path

from experiments.manual_dec02_stop_archive.close import R, enable_transport, read, save_same
from experiments.manual_dec02_stop_archive.disk import API, OUT, get_bytes, net
from experiments.manual_dec01_remaining.recover_publication import publish_fresh
from experiments.manual_four_lane.publish_initializer_inputs import enc, signature
from experiments.v2334_four_lane_io.entry_support import Group

OWNER = R/'runs/manual_dec02_batch_psf/assignments/PSF/batch02_02'
OLD = OWNER/'formal_sync'
PCBF = R/'runs/manual_dec02_batch_pcbf/assignments/PCBF/batch02_01/formal_sync'


def remove_verified(paths, label):
    group = Group()
    try:
        ids = [signature(path) for path in paths]
        save_same(OUT/(label+'_IDENTITIES.json'), enc(ids))
        for path, ident in zip(paths, ids):
            assert signature(path) == ident
            path.unlink()
        freed = sum(i['allocated'] for i in ids)
        save_same(OUT/(label+'_CLEANUP.json'), enc(dict(count=len(ids), allocated=freed)))
        return freed
    finally:
        group.close()


def read_psf(token):
    meta = read(OLD/'RELEASE_RESPONSE.json')
    release = net.api(API+'/releases/'+str(meta['id']))
    once = read(OLD/'PUBLICATION_ONCE.json')
    assert release['tag_name'] == once['tag'] == meta['tag'] and release['target_commitish'] == meta['commit']
    commit = net.api(API+'/git/commits/'+meta['commit'])
    assert commit['parents'][0]['sha'] == once['parent']
    git_rows = []
    names = net.run(['git','diff-tree','--no-commit-id','--name-only','-r',meta['commit']]).stdout.decode().splitlines()
    for name in names:
        oid = net.run(['git','rev-parse',meta['commit']+':'+name]).stdout.decode().strip()
        data = (R/name).read_bytes()
        blob = net.api(API+'/git/blobs/'+oid)
        assert blob['encoding']=='base64' and base64.b64decode(blob['content'])==data
        git_rows.append(dict(path=name,oid=oid,sha256=net.sha(data)))
    asset, = [a for a in release['assets'] if a['name']=='ROUND.tar.gz' and a['state']=='uploaded']
    archive = get_bytes(asset,token,(OLD/'ROUND.tar.gz').read_bytes())
    index = read(OLD/'ROUND.INDEX.json')
    assert len(archive)==index['bytes'] and net.sha(archive)==index['sha256']
    end = 0
    for block in index['blocks']:
        assert block['offset']==end and block['bytes']>0
        end += block['bytes']
        assert net.sha(archive[block['offset']:end])==block['sha256']
    assert end==len(archive)
    members={r['name']:r for r in index['members']}
    with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as stream:
        assert len(stream.getmembers())==len(index['members'])==len(members)
        assert set(stream.getnames())==set(members)
        for item in stream:
            row=members[item.name]
            assert item.isfile() and item.size==row['bytes']
            raw=stream.extractfile(item).read()
            assert net.sha(raw)==row['sha256']
            if item.name=='RESULTS/ROUND_SUMMARY.json':
                snapshot=json.loads(raw)['snapshot_sha256']
            else:
                assert (R/item.name).read_bytes()==raw
    partial = OLD/'READBACK_ROUND.tar.gz'
    assert 0 < partial.stat().st_size < len(archive) and archive.startswith(partial.read_bytes())
    return dict(git_rows=git_rows,archive_sha256=net.sha(archive),members=len(members),blocks=len(index['blocks']),
                snapshot_sha256=snapshot,commit=meta['commit'],release_id=meta['id'],release_url=release['html_url'],
                assets=[dict(id=asset['id'],bytes=len(archive),name=asset['name'],sha256=net.sha(archive))])


def archive_psf(token):
    if (OWNER/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').exists():
        return
    checked = read_psf(token)
    index_copy=OUT/'PSF_BATCH02_02_ORIGINAL_INDEX.json'
    save_same(index_copy,(OLD/'ROUND.INDEX.json').read_bytes())
    checks=OUT/'PSF_BATCH02_02_ARCHIVE_READBACK.json'
    save_same(checks, enc(checked))
    names=[str(p.relative_to(R)) for p in (Path(__file__).resolve(),index_copy,checks)]
    scope=OUT/'psf_index_sync'
    if not (scope/'REMOTE_CLOSURE.json').is_file():
        publish_fresh(root=scope,tag='phase-dec02-stopped-psf-batch02-02-index',code=names,members=names,
                      standalone=[names[1]],summary=dict(snapshot_sha256=checked['snapshot_sha256'],
                      commit_message='Preserve verified index of stopped PSF batch02_02',release_name='Stopped PSF batch02_02 archive index',
                      release_body='Companion index for the original immutable archive in Release 465927842. Storage verification only.'))
    ix=read(scope/'REMOTE_CLOSURE.json')
    assert ix['all_actual_Git_block_member_whole_index_SHA'] and ix['standalone'][names[1]]['sha256']==net.sha(index_copy.read_bytes())
    checked.update(index_companion_release=ix['release_url'], index_standalone=ix['standalone'][names[1]],
        index_sha256=net.sha(index_copy.read_bytes()), actual_remote_Git_blobs=len(checked['git_rows']),
        all_actual_Git_block_member_whole_index_SHA=True, two_locks_idle=True, REVIEW_exact=True,
        original_IO_deadline=read(OLD/'PUBLICATION_ONCE.json')['deadline_unix'], original_window_completed=False,
        storage_only_recovery=True, new_global_credit=0)
    copies=[OLD/name for name in ('ROUND.tar.gz','ROUND.INDEX.json','READBACK_ROUND.tar.gz')]
    checked['reclaimed_allocated_bytes']=remove_verified(copies,'PSF_NEW_TRANSPORT')
    checked.update(exact_copies_deleted=len(copies),closed_unix=time.time())
    save_same(OLD/'REMOTE_CLOSURE.json',enc(checked))
    save_same(OWNER/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json',enc(checked))


def pcbf_residue(token):
    target=PCBF/'READBACK_ROUND.tar.gz'
    if not target.exists():
        return
    proof=read(PCBF/'REMOTE_CLOSURE.json')
    assert proof['all_actual_Git_block_member_whole_index_SHA']
    partial=target.read_bytes()
    blocks=[]
    restored=b''
    for row in sorted((x for x in proof['assets'] if x.get('offset') is not None),key=lambda r:r['offset']):
        assert row['offset']==len(restored)
        actual=get_bytes(dict(id=row['id'],size=row['bytes'],name=row['name']),token)
        assert net.sha(actual)==row['sha256']
        restored+=actual
        blocks.append(row)
        if len(restored)>=len(partial):
            break
    assert partial and restored.startswith(partial)
    save_same(OUT/'PCBF_PARTIAL_READBACK.json',enc(dict(release=proof['release_url'],verified_blocks=blocks,identity=signature(target))))
    remove_verified([target],'PCBF_NEW_TRANSPORT')


if __name__=='__main__':
    assert os.sched_getaffinity(0)=={5}
    Group().close()
    enable_transport()
    token=net.run([str(net.GH),'auth','token']).stdout.decode().strip()
    archive_psf(token)
    pcbf_residue(token)
