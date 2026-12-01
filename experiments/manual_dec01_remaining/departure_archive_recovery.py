"""Recover an existing failed large Phase publication within its own I/O window."""

import base64
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
import os
import tarfile
import time
from urllib.parse import quote

from experiments.manual_dec01_remaining.afternoon_peer import read, sha
from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.publish_initializer_inputs import asset_transfer, enc, save, signature
from experiments.v2334_four_lane_io.entry_support import Group


REPO = transport.R
PART_SIZE = 4 * 1024**2


def digest(raw):
    return sha256(raw).hexdigest()


def recover(out, *, standalone=None):
    if os.sched_getaffinity(0) != {5} or (out/'REMOTE_CLOSURE.json').exists():
        raise ValueError('ACTIVE_CPU5_PHASE_IO_SCOPE_REQUIRED')
    Group().close()
    once = read(out/'PUBLICATION_ONCE.json')
    meta = read(out/'RELEASE_RESPONSE.json')

    def clock():
        if time.time() >= once['deadline_unix']:
            raise TimeoutError('ORIGINAL_IO_WINDOW_CLOSED')

    clock()
    repo = 'repos/'+transport.REPO
    release = transport.api(repo+'/releases/'+str(meta['id'])+'?phase_lookup='+str(time.time_ns()))
    commit = meta['commit']
    assert release['tag_name']==once['tag'] and release['target_commitish']==commit
    archive = out/'ROUND.tar.gz'
    index = out/'ROUND.INDEX.json'
    source = archive.read_bytes()
    idx = index.read_bytes()
    assert 3*(len(source)+len(idx))+1024**2 <= 272*1024**2
    parts = out/'PART_RECOVERY'
    parts.mkdir()
    git_names = transport.run(['git','diff-tree','--no-commit-id','--name-only','-r',commit]).stdout.decode().splitlines()

    def verify_git(name):
        clock()
        local = REPO/name
        raw = os.readlink(local).encode() if local.is_symlink() else local.read_bytes()
        oid = transport.run(['git','rev-parse',commit+':'+name]).stdout.decode().strip()
        remote = transport.api(repo+'/git/blobs/'+oid)
        assert remote['encoding']=='base64' and remote['size']==len(raw) and base64.b64decode(remote['content'])==raw
        return dict(path=name,oid=oid,bytes=len(raw),sha256=digest(raw))

    def transfer(spec):
        clock()
        name, raw = spec
        local, target = parts/name, parts/('READBACK_'+name)
        save(local,raw)
        candidates = [row for row in release['assets'] if row['name']==name]
        if candidates:
            row, = candidates
        else:
            row = json.loads(asset_transfer(release['upload_url'].split('{',1)[0]+'?name='+quote(name),source=local))
        if row['state']!='uploaded' or row['size']!=len(raw):
            raise ValueError('RECOVERED_ASSET_NOT_COMPLETE:'+name)
        asset_transfer('https://api.github.com/'+repo+'/releases/assets/'+str(row['id'])+
                       '?phase_readback='+str(time.time_ns()),target=target)
        if target.read_bytes()!=raw:
            raise ValueError('RECOVERED_ASSET_BYTES:'+name)
        return dict(id=row['id'],name=name,bytes=len(raw),sha256=digest(raw))

    specs = [(f'ROUND.tar.gz.part{i:02d}',source[offset:offset+PART_SIZE])
             for i,offset in enumerate(range(0,len(source),PART_SIZE))]
    with ThreadPoolExecutor(max_workers=4) as pool:
        git_rows = list(pool.map(verify_git,git_names))
        receipts = list(pool.map(transfer,[*specs,('ROUND.INDEX.json',idx)]))
    part_rows = [dict(row,offset=i*PART_SIZE) for i,row in enumerate(receipts[:-1])]
    index_row = receipts[-1]
    map_row = transfer(('ROUND.PARTS.json',enc(dict(archive='ROUND.tar.gz',bytes=len(source),sha256=digest(source),
                       index=index_row,ordered_parts=part_rows))))
    actual = b''.join((parts/('READBACK_'+name)).read_bytes() for name,_ in specs)
    returned_index = (parts/'READBACK_ROUND.INDEX.json').read_bytes()
    manifest = json.loads(returned_index)
    assert actual==source and returned_index==idx and manifest['sha256']==digest(actual)
    for row in manifest['blocks']:
        part = actual[row['offset']:row['offset']+row['bytes']]
        assert len(part)==row['bytes'] and digest(part)==row['sha256']
    members = {row['name']:row for row in manifest['members']}
    with tarfile.open(fileobj=io.BytesIO(actual),mode='r:gz') as stream:
        rows = stream.getmembers()
        assert len(rows)==len(members) and {row.name for row in rows}==members.keys()
        for item in rows:
            assert item.isfile()
            raw = stream.extractfile(item).read()
            assert len(raw)==members[item.name]['bytes'] and digest(raw)==members[item.name]['sha256']
            if item.name=='RESULTS/ROUND_SUMMARY.json':
                snapshot = json.loads(raw)['snapshot_sha256']
            elif item.name.startswith('SOURCE_ALIAS_TEXTS/'):
                assert raw==os.readlink(REPO/item.name.removeprefix('SOURCE_ALIAS_TEXTS/')).encode()
            else:
                assert raw==(REPO/item.name).read_bytes()
    extra = {}
    if standalone is not None:
        relative = str(standalone.relative_to(REPO))
        assert sha(standalone)==members[relative]['sha256']
        row = transfer((standalone.parent.name+'.'+standalone.name,standalone.read_bytes()))
        extra[relative] = dict(asset_id=row['id'],bytes=row['bytes'],sha256=row['sha256'],read_unix=time.time())
    clock()
    save(out/'ACTUAL_GIT_READBACK.json',enc(git_rows))
    copies = [archive,index,*sorted(parts.iterdir())]
    group = Group()
    try:
        identities = [signature(p) for p in copies]
        save(out/'VERIFIED_CLEANUP_IDENTITIES.json',enc(identities))
        for p, expected in zip(copies,identities,strict=True):
            assert signature(p)==expected
            p.unlink()
    finally:
        group.close()
    proof = dict(commit=commit,release_id=meta['id'],release_url=meta['url'],snapshot_sha256=snapshot,
        actual_remote_Git_blobs=len(git_rows),blocks=len(manifest['blocks']),members=len(members),
        original_IO_started=once['started_unix'],original_IO_deadline=once['deadline_unix'],closed_unix=time.time(),
        archive_sha256=digest(actual),index_sha256=digest(returned_index),part_map_asset=map_row,
        assets=[*part_rows,index_row,map_row],standalone=extra,exact_copies_deleted=len(copies),
        all_actual_Git_block_member_whole_index_SHA=True,same_window_part_recovery=True,
        reclaimed_allocated_bytes=sum(row['allocated'] for row in identities),new_global_credit=0,
        two_locks_idle=True,REVIEW_exact=True)
    save(out/'REMOTE_CLOSURE.json',enc(proof))
    return proof


def ready(root,method='PRIEST'):
    method_dir = root/'methods'/method
    qualification = method_dir/'SOURCE_QUALIFICATION.json'
    proof = recover(root.with_name(root.name+'_ready_sync'),standalone=qualification)
    source = read(root/'ACTUAL_INPUT_RECOVERY.json')
    freeze = root/'SOURCE_FREEZE.json'
    q = read(qualification)
    remote = proof['standalone'][str(qualification.relative_to(REPO))]
    assert proof['snapshot_sha256']==source['snapshot_sha256']==read(freeze)['snapshot_sha256']
    evidence = {row['evidence_path']:row['evidence_sha256'] for row in q['gates'].values()}
    save(method_dir/'REMOTE_READY_RECEIPT.json',enc(dict(method=method,capture_layout=q['capture_layout'],
        qualification_sha256=sha(qualification),actual_remote_asset_bytes_sha256=remote['sha256'],
        actual_remote_asset_size=remote['bytes'],asset_id=remote['asset_id'],actual_read_unix=remote['read_unix'],
        source_release_id=source['release_id'],release_id=proof['release_id'],core_sha256=sha(freeze),
        actual_qualification_archive_verified=True,evidence_sha256=evidence)))
    save(root/'READY_REMOTE_CLOSURE.json',enc(proof))
    return proof


if __name__ == '__main__':
    from experiments.manual_dec01_remaining.departure_supervisor import ROOT
    print(json.dumps(ready(ROOT),sort_keys=True))
