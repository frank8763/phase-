"""Publish one closed Phase evidence scope and verify actual remote bytes."""
import base64
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import tarfile
import time
import urllib.parse

from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.publish_initializer_inputs import asset_transfer, signature, save
from experiments.v2334_four_lane_io.entry_support import Group

R = transport.R


def publish(*, root, tag, code, members, summary, cleanup=(), source_snapshot=None, standalone=()):
    if os.sched_getaffinity(0) != {5} or root.exists():
        raise ValueError('NEW_CPU5_CLOSED_PUBLICATION_SCOPE_REQUIRED')
    if transport.run(['git','diff','--cached','--name-only']).stdout.strip():
        raise ValueError('PRESERVE_FOREIGN_STAGED_INDEX')
    snapshot=None
    if source_snapshot is not None:
        from experiments.manual_four_lane.source_snapshot import load_snapshot
        snapshot=load_snapshot(source_snapshot)
    for name in members:
        path=R/name
        if not path.is_relative_to(R) or '..' in path.parts or not path.is_file():
            raise ValueError('EXACT_REGULAR_PHASE_MEMBER_REQUIRED:'+name)
        if path.is_symlink():
            row=None if snapshot is None else snapshot['aliases'].get(name)
            if (row is None or os.readlink(path)!=row['link'] or path.resolve()!=R/row['target']
                    or transport.sha(path.read_bytes())!=row['sha256']):
                raise ValueError('EXACT_FROZEN_SOURCE_ALIAS_REQUIRED')
    start=time.time()
    def clock():
        if time.time() >= start+900:
            raise TimeoutError('ORIGINAL_CLOSED_IO_WINDOW')
    group=Group()
    group.close()
    parent=transport.run(['git','rev-parse','HEAD']).stdout.decode().strip()
    repository='repos/'+transport.REPO
    missing=transport.run([str(transport.GH),'api',repository+'/releases/tags/'+tag],check=False)
    if not missing.returncode or json.loads(missing.stdout).get('status')!='404':
        raise ValueError('NEW_RELEASE_ABSENCE_REQUIRED')
    root.mkdir()
    save(root/'PUBLICATION_ONCE.json',transport.encoded(dict(
        parent=parent,tag=tag,started_unix=start,deadline_unix=start+900)))
    payload={name:(R/name).read_bytes() for name in members}
    if snapshot is not None:
        for name,expected_sha in snapshot['files'].items():
            data=(R/name).read_bytes()
            if transport.sha(data)!=expected_sha:
                raise ValueError('SOURCE_CHANGED_BEFORE_PUBLICATION:'+name)
            payload[name]=data
        for name,row in snapshot['aliases'].items():
            payload['SOURCE_ALIAS_TEXTS/'+name]=row['link'].encode()
    payload['RESULTS/ROUND_SUMMARY.json']=transport.encoded(summary)
    transport.ARCHIVE='ROUND.tar.gz'
    archive,index=transport.package(payload)
    if 2*(len(archive)+len(index))+1048576 > 272*1024**2:
        raise ValueError('SERIAL_TRANSPORT_PREHOLD')
    save(root/'ROUND.tar.gz',archive)
    save(root/'ROUND.INDEX.json',index)
    selected=sorted(set(code))
    expected={name:(os.readlink(R/name).encode() if (R/name).is_symlink()
                    else (R/name).read_bytes()) for name in selected}
    changed=[]
    for name in selected:
        old=transport.run(['git','show','HEAD:'+name],check=False)
        if old.returncode or old.stdout!=expected[name]:
            changed.append(name)
    if not changed:
        raise ValueError('NEW_RESULTS_REQUIRED_FOR_COMMIT')
    transport.run(['git','add','-f','--',*changed])
    if set(transport.run(['git','diff','--cached','--name-only']).stdout.decode().splitlines())!=set(changed):
        raise ValueError('EXACT_RESULT_INDEX_REQUIRED')
    transport.run(['git','commit','-m',summary['commit_message']])
    commit=transport.run(['git','rev-parse','HEAD']).stdout.decode().strip()
    transport.run(['git','push','origin','HEAD:refs/heads/main'],timeout=30)
    if transport.run(['git','ls-remote','--heads','origin','refs/heads/main'],timeout=5).stdout.decode().split()[0]!=commit:
        raise ValueError('ACTUAL_REMOTE_REF')
    def git_read(name):
        oid=transport.run(['git','rev-parse',commit+':'+name]).stdout.decode().strip()
        response=transport.api(repository+'/git/blobs/'+oid)
        actual=base64.b64decode(response['content'])
        if response['encoding']!='base64' or response['size']!=len(actual) or actual!=expected[name]:
            raise ValueError('ACTUAL_REMOTE_GIT_BYTES:'+name)
        return dict(path=name,oid=oid,bytes=len(actual),sha256=transport.sha(actual))
    with ThreadPoolExecutor(max_workers=4) as pool:
        git_rows=list(pool.map(git_read,changed))
    clock()
    release=transport.api(repository+'/releases',value=dict(
        tag_name=tag,target_commitish=commit,name=summary['release_name'],draft=False,prerelease=False,
        body=summary['release_body']))
    save(root/'RELEASE_RESPONSE.json',transport.encoded(dict(
        id=release['id'],url=release['html_url'],commit=commit,tag=tag)))
    assets=[]
    for name,raw in (('ROUND.tar.gz',archive),('ROUND.INDEX.json',index)):
        url=release['upload_url'].split('{',1)[0]+'?name='+urllib.parse.quote(name)
        try:
            asset=json.loads(asset_transfer(url,source=root/name))
        except Exception:
            found=[row for row in transport.api(repository+'/releases/'+str(release['id'])+'/assets')
                   if row['name']==name and row['size']==len(raw)]
            if len(found)!=1:
                raise
            asset,=found
        if asset['size']!=len(raw):
            raise ValueError('UPLOADED_ASSET_SIZE')
        target=root/('READBACK_'+name)
        asset_transfer('https://api.github.com/'+repository+'/releases/assets/'+str(asset['id']),target=target)
        if target.read_bytes()!=raw:
            raise ValueError('ACTUAL_REMOTE_ASSET_BYTES')
        assets.append(dict(name=name,id=asset['id'],bytes=len(raw),sha256=transport.sha(raw)))
    actual=(root/'READBACK_ROUND.tar.gz').read_bytes()
    returned=json.loads((root/'READBACK_ROUND.INDEX.json').read_bytes())
    for block in returned['blocks']:
        data=actual[block['offset']:block['offset']+block['bytes']]
        if len(data)!=block['bytes'] or transport.sha(data)!=block['sha256']:
            raise ValueError('ACTUAL_REMOTE_BLOCK_BYTES')
    with tarfile.open(fileobj=io.BytesIO(actual),mode='r:gz') as stream:
        rows=stream.getmembers()
        if len(rows)!=len(payload) or {row.name for row in rows}!=set(payload):
            raise ValueError('ACTUAL_REMOTE_MEMBER_SET')
        for row in rows:
            if not row.isfile() or stream.extractfile(row).read()!=payload[row.name]:
                raise ValueError('ACTUAL_REMOTE_MEMBER_BYTES:'+row.name)
    clock()
    proof=dict(commit=commit,release_id=release['id'],release_url=release['html_url'],
        original_IO_started=start,original_IO_deadline=start+900,
        actual_remote_Git_blobs=len(git_rows),members=len(payload),blocks=len(returned['blocks']),
        all_actual_Git_block_member_whole_index_SHA=True,
        archive_sha256=transport.sha(archive),index_sha256=transport.sha(index),
        assets=assets,snapshot_sha256=summary.get('snapshot_sha256'),new_global_credit=0)
    standalone_receipts={}
    for name in standalone:
        if name not in payload:
            raise ValueError('STANDALONE_MUST_BE_SELECTED_ARCHIVE_MEMBER')
        raw=payload[name]
        local=R/name
        asset_name=local.parent.name+'.'+local.name
        url=release['upload_url'].split('{',1)[0]+'?name='+urllib.parse.quote(asset_name)
        asset=json.loads(asset_transfer(url,source=local))
        returned=root/('READBACK_'+asset_name)
        asset_transfer('https://api.github.com/'+repository+'/releases/assets/'+str(asset['id']),target=returned)
        if returned.read_bytes()!=raw or asset['size']!=len(raw):
            raise ValueError('ACTUAL_STANDALONE_ASSET_BYTES')
        standalone_receipts[name]=dict(asset_id=asset['id'],bytes=len(raw),sha256=transport.sha(raw),
                                      read_unix=time.time(),transport_path=str(returned.relative_to(R)))
    clock()
    proof['standalone']=standalone_receipts
    save(root/'ACTUAL_GIT_READBACK.json',transport.encoded(git_rows))
    paths=[root/name for name in ('ROUND.tar.gz','ROUND.INDEX.json','READBACK_ROUND.tar.gz','READBACK_ROUND.INDEX.json')]
    paths.extend(R/row['transport_path'] for row in standalone_receipts.values())
    for path in cleanup:
        name=str(path.relative_to(R))
        if name not in payload or path.read_bytes()!=payload[name]:
            raise ValueError('CLEANUP_REQUIRES_EXACT_VERIFIED_SCOPE_MEMBER')
        paths.append(path)
    group=Group()
    try:
        identities=[signature(path) for path in paths]
        save(root/'VERIFIED_CLEANUP_IDENTITIES.json',transport.encoded(identities))
        for path,identity in zip(paths,identities,strict=True):
            if signature(path)!=identity:
                raise ValueError('SHA_SIZE_MTIME_DEVICE_INODE_CHANGED')
            path.unlink()
    finally:
        group.close()
    proof.update(closed_unix=time.time(),REVIEW_exact=True,two_locks_idle=True,
                 exact_copies_deleted=len(paths),reclaimed_allocated_bytes=sum(row['allocated'] for row in identities))
    save(root/'REMOTE_CLOSURE.json',transport.encoded(proof))
    return proof
