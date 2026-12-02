"""Evict only proven, untracked, closed transport copies from Phase cloud folders."""
import base64
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import time

from experiments.manual_four_lane import publish as net
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.manual_four_lane.publish_initializer_inputs import enc, save, signature
from experiments.v2334_four_lane_io.entry_support import Group

R = net.R
OUT = R/'runs/manual_dec02_stop_archive'
SCOPES = [('v1025_full_route_entry','nav2_v1025_20261111'),('v1047_day_relay_20261111','nav2_v1047_20261111'),('v1082_guarded_saved_continuation','nav2_v1080_v1082_20261112'),('v1083_braking_reserve_validation','nav2_v1083_20261112')]
API = 'repos/'+net.REPO
sha = net.sha


def protected():
    refs = set(subprocess.check_output(['git','ls-files','-z'],cwd=R).decode().split('\0'))
    for index in (R/'runs').glob('manual_*/FROZEN_SOURCE_INPUTS.json.gz'):
        snapshot = load_snapshot(index)
        refs.update(snapshot['files'])
        refs.update(snapshot['aliases'])
        refs.update(row['target'] for row in snapshot['aliases'].values())
    for path, key in [('v2181_combined_close_reservation/CLOSED_BAND_INVENTORY.json.gz','rows'),('v2152_weekend_research_program/CLOSED_V2184_PREPARATION_BAND.json','exact_inventory')]:
        blob=(R/'runs'/path).read_bytes()
        refs.update(x['path'] for x in json.loads(gzip.decompress(blob) if path.endswith('.gz') else blob)[key])
    for directory, dirs, files in os.walk(R,followlinks=False):
        if '.git' in dirs:
            dirs.remove('.git')
        for n in dirs+files:
            p=Path(directory)/n
            if p.is_symlink():
                # Compare lexically. Do not inspect external symlink targets.
                target=os.path.normpath(os.path.join(directory,os.readlink(p)))
                if target.startswith(str(R)+'/'):
                    refs.add(os.path.relpath(target,R))
    return refs


def get_bytes(asset,token,expected=None):
    size=asset['size']
    url='https://api.github.com/'+API+'/releases/assets/'+str(asset['id'])
    def fetch(bounds):
        start,stop=bounds
        h={'Authorization':'Bearer '+token}
        cfg=''.join('header = '+json.dumps(k+': '+v)+'\n' for k,v in h.items()).encode()
        for attempt in range(3):
            args=['curl','--fail','--silent','--location','--ipv4','--http1.1','--max-time','40','--config','-','-H','Accept: application/octet-stream']
            if stop-start < size:
                args.extend(['--range',f'{start}-{stop-1}'])
            resp=subprocess.run([*args,'--url',url+'?phase_read='+str(time.time_ns())],input=cfg,capture_output=True)
            if not resp.returncode and len(resp.stdout)==stop-start and (expected is None or expected[start:stop]==resp.stdout):
                return resp.stdout
        raise IOError('Cannot verify remote byte range '+asset['name']+' '+str(start))
    if expected is None and size>4*1024**2:
        raise ValueError('Expected bytes required for large archive range check')
    spans=[(i,min(size,i+2**21)) for i in range(0,size,2**21)]
    with ThreadPoolExecutor(max_workers=3) as workers:
        data=b''.join(workers.map(fetch,spans))
    if len(data)!=size or (expected is not None and data!=expected):
        raise ValueError('Asset bytes differ')
    if asset.get('digest') and asset['digest']!='sha256:'+sha(data):
        raise ValueError('GitHub asset digest differs')
    return data


def verify_group(folder,record,refs):
    cloud=R/'runs'/folder/'cloud'
    index=R/'records'/record/'RECORD_INDEX.json'
    target=json.loads(index.read_bytes())
    release=net.api(API+'/releases/tags/'+target['release_tag']+'?phase_read='+str(time.time_ns()))
    assert release['tag_name']==target['release_tag'] and not release['draft']
    assets={a['name']:a for a in release['assets'] if a['state']=='uploaded'}
    token=net.run([str(net.GH),'auth','token']).stdout.decode().strip()
    remote_index=get_bytes(assets['RECORD_INDEX.json'],token)
    groups=json.loads(remote_index)['archives']
    checked=[]
    for spec in target['archives']:
        exact=[g for g in groups if g['group']==spec['group'] and g['parts']==spec['parts'] and g['archive_sha256']==spec['archive_sha256']]
        assert len(exact)==1
        inv=cloud/(spec['group']+'.INVENTORY.json')
        check_inv=get_bytes(assets[inv.name],token,inv.read_bytes())
        parts=[]; identities=[]
        for block in spec['parts']:
            name=block['name']
            assert Path(name).name==name and name.startswith(spec['group']+'.tar.zst.part')
            path=cloud/name
            assert path.resolve()==path and str(path.relative_to(R)) not in refs
            ident=signature(path)
            assert ident['bytes']==block['bytes'] and ident['sha256']==block['sha256']
            data=get_bytes(assets[name],token,path.read_bytes())
            parts.append(data); identities.append(ident)
        archive=b''.join(parts)
        assert len(archive)==spec['archive_bytes'] and sha(archive)==spec['archive_sha256']
        tar=subprocess.run(['zstd','-dq','-c'],input=archive,capture_output=True,check=True).stdout
        members={row['path']:row for row in json.loads(check_inv)['files']}
        with tarfile.open(fileobj=io.BytesIO(tar)) as stream:
            assert len(stream.getmembers())==len(members) and set(stream.getnames())==members.keys()
            for item in stream:
                row=members[item.name]
                assert item.isfile() and item.size==row['bytes'] and sha(stream.extractfile(item).read())==row['sha256']
        checked.append(dict(archive_sha256=sha(archive),inventory_sha256=sha(check_inv),members=len(members),copies=identities))
    return dict(folder=folder,release=release['html_url'],index_asset_id=assets['RECORD_INDEX.json']['id'],index_sha256=sha(remote_index),checked=checked)


def main():
    assert os.sched_getaffinity(0)=={5}
    OUT.mkdir(exist_ok=True)
    Group().close()
    refs=protected()
    for folder, record in SCOPES:
        proof=OUT/(folder+'_EVICTION.json')
        if proof.is_file():
            print(folder,'retained receipt',flush=True)
            continue
        data=verify_group(folder,record,refs)
        rows=[r for g in data['checked'] for r in g['copies']]
        group=Group()
        try:
            assert all(signature(R/r['path'])==r for r in rows)
            save(OUT/(folder+'_VERIFIED.json'),enc(data))
            for row in rows:
                path=R/row['path']
                assert signature(path)==row
                path.unlink()
            data['released_allocated_bytes']=sum(r['allocated'] for r in rows)
            save(proof,enc(data))
            print(folder,data['released_allocated_bytes'],flush=True)
        finally:
            group.close()


if __name__=='__main__':
    main()
