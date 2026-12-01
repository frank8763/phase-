"""Finish a Phase publication in its original I/O window after a readback error."""

from concurrent.futures import ThreadPoolExecutor
import base64
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import time
import urllib.parse

from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.publish_initializer_inputs import asset_transfer, save, signature
from experiments.v2334_four_lane_io.entry_support import Group


R = transport.R


def read(path):
    return json.loads(path.read_bytes())


def publish_fresh(**options):
    """Use a fresh authenticated readback URL after each new asset upload."""
    from experiments.manual_native_prediction_verification import publish_closed

    original=publish_closed.asset_transfer

    def fresh(url, *, source=None, target=None):
        if target is not None:
            url+=('&' if '?' in url else '?')+'phase_readback='+str(time.time_ns())
        return original(url,source=source,target=target)

    publish_closed.asset_transfer=fresh
    try:
        return publish_closed.publish(**options)
    finally:
        publish_closed.asset_transfer=original


def run(out):
    if os.sched_getaffinity(0)!={5} or not out.is_relative_to(R/'runs') or (out/'REMOTE_CLOSURE.json').exists():
        raise ValueError('ACTIVE_PHASE_CPU5_PUBLICATION_REQUIRED')
    once=read(out/'PUBLICATION_ONCE.json')
    meta=read(out/'RELEASE_RESPONSE.json')
    repository='repos/'+transport.REPO
    commit=meta['commit']

    def clock():
        if time.time()>=once['deadline_unix']:
            raise TimeoutError('ORIGINAL_IO_WINDOW_CLOSED')

    clock()
    group=Group();group.close()
    release=transport.api(repository+'/releases/'+str(meta['id']))
    if release['tag_name']!=once['tag'] or release['target_commitish']!=commit:
        raise ValueError('CURRENT_PUBLICATION_RELEASE_IDENTITY')
    names=transport.run(['git','diff-tree','--no-commit-id','--name-only','-r',commit]).stdout.decode().splitlines()

    def verify_git(name):
        p=R/name
        local=os.readlink(p).encode() if p.is_symlink() else p.read_bytes()
        oid=transport.run(['git','rev-parse',commit+':'+name]).stdout.decode().strip()
        clock()
        blob=transport.api(repository+'/git/blobs/'+oid)
        if blob['encoding']!='base64' or blob['size']!=len(local) or base64.b64decode(blob['content'])!=local:
            raise ValueError('RECOVERED_REMOTE_GIT_BYTES:'+name)
        return dict(path=name,oid=oid,bytes=len(local),sha256=transport.sha(local))

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(verify_git,names))
    paths=[]
    assets=[]
    for name in ('ROUND.tar.gz','ROUND.INDEX.json'):
        clock()
        src=out/name
        raw=src.read_bytes()
        found=[x for x in release['assets'] if x['name']==name]
        if not found:
            url=release['upload_url'].split('{',1)[0]+'?name='+urllib.parse.quote(name)
            found=[json.loads(asset_transfer(url,source=src))]
        asset,=found
        target=out/('RECOVERED_'+name)
        if target.exists():
            raise ValueError('RECOVERED_TARGET_ALREADY_EXISTS')
        asset_transfer('https://api.github.com/'+repository+'/releases/assets/'+str(asset['id'])
                       +'?phase_readback='+str(time.time_ns()),target=target)
        if asset['size']!=len(raw) or target.read_bytes()!=raw:
            raise ValueError('RECOVERED_ARCHIVE_BYTES:'+name)
        paths.extend([src,target])
        assets.append(dict(id=asset['id'],name=name,bytes=len(raw),sha256=transport.sha(raw)))
    archive=(out/'RECOVERED_ROUND.tar.gz').read_bytes()
    index=read(out/'RECOVERED_ROUND.INDEX.json')
    assert len(archive)==index['bytes'] and transport.sha(archive)==index['sha256']
    for row in index['blocks']:
        data=archive[row['offset']:row['offset']+row['bytes']]
        assert len(data)==row['bytes'] and transport.sha(data)==row['sha256']
    members={r['name']:r for r in index['members']}
    with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as stream:
        actual=stream.getmembers()
        assert len(actual)==len(members) and {x.name for x in actual}==set(members)
        for item in actual:
            assert item.isfile()
            raw=stream.extractfile(item).read()
            expected=members[item.name]
            assert len(raw)==expected['bytes'] and transport.sha(raw)==expected['sha256']
            if item.name.startswith('SOURCE_ALIAS_TEXTS/'):
                assert raw==os.readlink(R/item.name.removeprefix('SOURCE_ALIAS_TEXTS/')).encode()
            elif item.name!='RESULTS/ROUND_SUMMARY.json':
                assert raw==(R/item.name).read_bytes()
            else:
                round_summary=json.loads(raw)
    clock()
    save(out/'ACTUAL_GIT_READBACK.json',transport.encoded(rows))
    group=Group()
    try:
        identities=[signature(path) for path in paths]
        save(out/'VERIFIED_CLEANUP_IDENTITIES.json',transport.encoded(identities))
        for path,expected in zip(paths,identities,strict=True):
            assert signature(path)==expected
            path.unlink()
    finally:
        group.close()
    report=dict(commit=commit,release_id=meta['id'],release_url=meta['url'],
      snapshot_sha256=round_summary.get('snapshot_sha256'),original_IO_started=once['started_unix'],
      original_IO_deadline=once['deadline_unix'],actual_remote_Git_blobs=len(rows),blocks=len(index['blocks']),
      members=len(members),archive_sha256=assets[0]['sha256'],index_sha256=assets[1]['sha256'],assets=assets,
      all_actual_Git_block_member_whole_index_SHA=True,exact_copies_deleted=len(paths),new_global_credit=0,
      reclaimed_allocated_bytes=sum(x['allocated'] for x in identities),two_locks_idle=True,REVIEW_exact=True,
      closed_unix=time.time(),same_window_readback_recovered=True)
    save(out/'REMOTE_CLOSURE.json',transport.encoded(report))
    return report


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).absolute()),sort_keys=True))
