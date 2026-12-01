"""Publish the exact frozen source using bounded independently read-back parts."""

import base64
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
import os
import tarfile
import time
from urllib.parse import quote

from experiments.manual_dec01_remaining.departure_supervisor import REPO, ROOT
from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.publish_initializer_inputs import asset_transfer, enc, save, signature
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.v2334_four_lane_io.entry_support import Group


TAG = 'phase-dec01-priest-steering-transition-source-20261201'
PART_BYTES = 4 * 1024**2
SERIAL_CAP = 272 * 1024**2


def digest(data):
    return sha256(data).hexdigest()


def publish(*, ROOT=ROOT, TAG=TAG):
    out = ROOT.with_name(ROOT.name+'_source_sync')
    if os.sched_getaffinity(0) != {5} or out.exists() or (ROOT/'ACTUAL_INPUT_RECOVERY.json').exists():
        raise ValueError('FRESH_SINGLE_CPU5_PROFILE_SOURCE_TRANSPORT_REQUIRED')
    if transport.run(['git','diff','--cached','--name-only']).stdout.strip():
        raise ValueError('FOREIGN_STAGED_INDEX')
    Group().close()
    index_path = ROOT/'FROZEN_SOURCE_INPUTS.json.gz'
    snapshot_sha = digest(index_path.read_bytes())
    core = json.loads((ROOT/'SOURCE_FREEZE.json').read_bytes())
    grant = json.loads((ROOT/'AUTHORIZATION.json').read_bytes())
    if (snapshot_sha != core['snapshot_sha256'] or time.time() >= grant['new_vehicle_cutoff_unix']
            or time.time()+5410 >= grant['latest_close_unix']):
        raise ValueError('STALE_SOURCE_OR_QUALIFICATION_WINDOW')
    snapshot = load_snapshot(index_path)
    source = {}
    for name, expected in snapshot['files'].items():
        raw = (REPO/name).read_bytes()
        if digest(raw) != expected:
            raise ValueError('PROFILE_FROZEN_SOURCE_CHANGED:'+name)
        source[name] = raw
    for name, row in snapshot['aliases'].items():
        p = REPO/name
        if os.readlink(p) != row['link'] or p.resolve() != REPO/row['target']:
            raise ValueError('PROFILE_FROZEN_ALIAS_CHANGED:'+name)
        source['SOURCE_ALIAS_TEXTS/'+name] = row['link'].encode()
    scope = ('experiments/manual_dec01_remaining','experiments/manual_four_lane','experiments/manual_four_lane_batch')
    if ROOT.name.startswith('manual_dec02_matched_'):
        scope += ('experiments/manual_dec01_memory','experiments/manual_native_prediction_verification/verify.py')
    changed = transport.run(['git','diff','--name-only','--',*scope]).stdout.decode().splitlines()
    added = transport.run(['git','ls-files','--others','--exclude-standard','--',*scope]).stdout.decode().splitlines()
    names = set(changed+added)
    names.update(str(p.relative_to(REPO)) for p in ROOT.rglob('*') if p.is_file())
    if ROOT.name.startswith('manual_dec02_matched_'):
        from experiments.manual_dec01_memory.night import REGISTRY, COHORT, VERSIONS
        names.update(str(p.relative_to(REPO)) for p in (REGISTRY,COHORT,VERSIONS))
    tracked = {}
    for name in sorted(names):
        p = REPO/name
        if p.is_symlink():
            if name not in snapshot['aliases']:
                raise ValueError('UNBOUND_SYMLINK_IN_PROFILE_RESULTS')
            tracked[name] = os.readlink(p).encode()
            source[name] = p.read_bytes()
        else:
            tracked[name] = p.read_bytes()
            source[name] = tracked[name]
    source['RESULTS/ROUND_SUMMARY.json'] = enc(dict(snapshot_sha256=snapshot_sha, source_qualified=False,
        actual_source_files=len(snapshot['files']), formal_starts=0, vehicle_steps=0))
    transport.ARCHIVE = 'ROUND.tar.gz'
    archive, index = transport.package(source)
    if 2*(len(archive)+len(index))+1024**2 > SERIAL_CAP:
        raise ValueError('PROFILE_SOURCE_TRANSPORT_PREHOLD')

    started = time.time()
    deadline = started+900
    repo = 'repos/'+transport.REPO
    absence = transport.run([str(transport.GH),'api',repo+'/releases/tags/'+TAG+'?phase_absence='+str(time.time_ns())],check=False)
    if not absence.returncode or json.loads(absence.stdout).get('status') != '404':
        raise ValueError('PROFILE_RELEASE_NOT_ABSENT')
    out.mkdir()
    parent = transport.run(['git','rev-parse','HEAD']).stdout.decode().strip()
    save(out/'PUBLICATION_ONCE.json',enc(dict(started_unix=started,deadline_unix=deadline,parent=parent,tag=TAG)))

    def clock():
        if time.time() >= deadline:
            raise TimeoutError('PROFILE_SOURCE_ORIGINAL_IO_WINDOW')

    commit_names = []
    for name, raw in tracked.items():
        old = transport.run(['git','show','HEAD:'+name],check=False)
        if old.returncode or old.stdout != raw:
            commit_names.append(name)
    if not commit_names:
        raise ValueError('NEW_PROFILE_SOURCE_REQUIRES_NEW_GIT_BYTES')
    transport.run(['git','add','-f','--',*commit_names])
    assert set(transport.run(['git','diff','--cached','--name-only']).stdout.decode().splitlines()) == set(commit_names)
    transport.run(['git','commit','-m','Freeze the Phase qualification source '+ROOT.name])
    commit = transport.run(['git','rev-parse','HEAD']).stdout.decode().strip()
    transport.run(['git','push','origin','HEAD:refs/heads/main'],timeout=30)
    assert transport.run(['git','ls-remote','--heads','origin','refs/heads/main'],timeout=5).stdout.decode().split()[0] == commit

    def verify_git(name):
        clock()
        oid = transport.run(['git','rev-parse',commit+':'+name]).stdout.decode().strip()
        item = transport.api(repo+'/git/blobs/'+oid)
        actual = base64.b64decode(item['content'])
        assert item['encoding']=='base64' and item['size']==len(actual) and actual==tracked[name]
        return dict(path=name,oid=oid,bytes=len(actual),sha256=digest(actual))

    with ThreadPoolExecutor(max_workers=4) as pool:
        git_rows = list(pool.map(verify_git,commit_names))
    save(out/'ACTUAL_GIT_READBACK.json',enc(git_rows))
    clock()
    release = transport.api(repo+'/releases',value=dict(tag_name=TAG,target_commitish=commit,
        name=ROOT.name+' frozen source',draft=False,prerelease=False,
        body='Actual frozen source. ROUND.PARTS.json identifies exact archive parts in reconstruction order.'))
    meta = dict(id=release['id'],url=release['html_url'],commit=commit,tag=TAG)
    save(out/'RELEASE_RESPONSE.json',enc(meta))

    def transfer(spec):
        clock()
        name, raw = spec
        local, target = out/name, out/('READBACK_'+name)
        save(local,raw)
        url = release['upload_url'].split('{',1)[0]+'?name='+quote(name)
        try:
            row = json.loads(asset_transfer(url,source=local))
        except RuntimeError:
            assets = transport.api(repo+'/releases/'+str(release['id'])+'/assets?phase_lookup='+str(time.time_ns()))
            matches = [item for item in assets if item['name']==name and item['state']=='uploaded' and item['size']==len(raw)]
            if len(matches)!=1:
                raise
            row, = matches
        if row['state'] != 'uploaded' or row['size'] != len(raw):
            raise ValueError('PROFILE_RELEASE_ASSET_UPLOAD:'+name)
        for attempt in range(3):
            clock()
            try:
                asset_transfer('https://api.github.com/'+repo+'/releases/assets/'+str(row['id'])+
                               '?phase_readback='+str(time.time_ns()),target=target)
                if target.read_bytes()==raw:
                    break
            except RuntimeError:
                if attempt==2:
                    raise
        if target.read_bytes() != raw:
            raise ValueError('PROFILE_RELEASE_ASSET_READBACK:'+name)
        return dict(name=name,id=row['id'],bytes=len(raw),sha256=digest(raw))

    specs = [(f'ROUND.tar.gz.part{i:02d}',archive[offset:offset+PART_BYTES])
             for i, offset in enumerate(range(0,len(archive),PART_BYTES))]
    with ThreadPoolExecutor(max_workers=4) as pool:
        receipts = list(pool.map(transfer,[*specs,('ROUND.INDEX.json',index)]))
    offsets = [dict(row,offset=i*PART_BYTES) for i,row in enumerate(receipts[:-1])]
    map_data = enc(dict(archive='ROUND.tar.gz',bytes=len(archive),sha256=digest(archive),
                        index=receipts[-1],ordered_parts=offsets))
    map_row = transfer(('ROUND.PARTS.json',map_data))
    actual = b''.join((out/('READBACK_'+name)).read_bytes() for name,_ in specs)
    actual_index = (out/'READBACK_ROUND.INDEX.json').read_bytes()
    manifest = json.loads(actual_index)
    assert actual==archive and actual_index==index and manifest['sha256']==digest(actual)
    for row in manifest['blocks']:
        block = actual[row['offset']:row['offset']+row['bytes']]
        assert len(block)==row['bytes'] and digest(block)==row['sha256']
    with tarfile.open(fileobj=io.BytesIO(actual),mode='r:gz') as tar:
        rows = tar.getmembers()
        assert len(rows)==len(source) and {row.name for row in rows}==source.keys()
        for row in rows:
            assert row.isfile() and tar.extractfile(row).read()==source[row.name]
    clock()
    copies = []
    for row in [*receipts,map_row]:
        copies.extend((out/row['name'],out/('READBACK_'+row['name'])))
    group = Group()
    try:
        identities = [signature(p) for p in copies]
        save(out/'VERIFIED_CLEANUP_IDENTITIES.json',enc(identities))
        for p, expected in zip(copies,identities,strict=True):
            assert signature(p)==expected
            p.unlink()
    finally:
        group.close()
    proof = dict(commit=commit,release_id=meta['id'],release_url=meta['url'],snapshot_sha256=snapshot_sha,
        actual_remote_Git_blobs=len(git_rows),members=len(source),blocks=len(manifest['blocks']),
        archive_sha256=digest(actual),index_sha256=digest(actual_index),assets=[*offsets,receipts[-1],map_row],
        part_map_asset=map_row,original_IO_started=started,original_IO_deadline=deadline,closed_unix=time.time(),
        all_actual_Git_block_member_whole_index_SHA=True,every_actual_remote_block_member_whole_index_SHA=True,
        actual_source_files=len(snapshot['files']),source_qualified=False,algorithm_starts=0,
        two_locks_idle=True,REVIEW_exact=True,exact_copies_deleted=len(copies),
        reclaimed_allocated_bytes=sum(row['allocated'] for row in identities),new_global_credit=0)
    save(out/'REMOTE_CLOSURE.json',enc(proof))
    save(ROOT/'ACTUAL_INPUT_RECOVERY.json',enc(proof))
    return proof


if __name__ == '__main__':
    print(json.dumps(publish(),sort_keys=True))
