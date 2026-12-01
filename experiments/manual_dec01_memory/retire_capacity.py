"""Retire individually verified, closed capacity fixtures, preserving all formal data."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import time

from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.publish_initializer_inputs import enc, save, signature
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.v2242_current_census_binding.census import verify_inventory
from experiments.v2334_four_lane_io.entry_support import Group

R = transport.R
OUT = R/'runs/manual_dec01_memory_cleanup'
RELEASES = dict(stream=464315536, low_speed_dependency=464349347, signed_origin=464367578,
                departure_profile=464488676, departure_straight=464686835)
RELATIVE = Path('capacity_qualification/PRIEST/actual/DWA_PREDICTIONS.pack')


def read(path):
    return json.loads(path.read_bytes())


def digest(data):
    return sha256(data).hexdigest()


def verified_bytes(asset):
    base = 'repos/'+transport.REPO+'/releases/assets/'+str(asset['id'])
    for attempt in range(3):
        response = subprocess.run([str(transport.GH),'api',base+'?phase_readback='+str(time.time_ns()),
                                   '-H','Accept: application/octet-stream'],capture_output=True,timeout=100)
        if not response.returncode and len(response.stdout)==asset['bytes'] and digest(response.stdout)==asset['sha256']:
            return response.stdout
    raise ValueError('Remote asset bytes unavailable: '+asset['name'])


def inspect(label, release):
    root = R/'runs'/('manual_dec01_priest_'+label+'_production')
    path = root/RELATIVE
    if path.resolve()!=path or subprocess.run(['git','ls-files','--error-unmatch','--',str(path.relative_to(R))],
                                              cwd=R,capture_output=True).returncode!=1:
        raise ValueError('Local capacity output is linked or tracked')
    own = path.parent.parent
    recheck_closed(root)
    completion = read(own/'COMPLETION.json')
    assert completion['passed'] and completion['result_sha256']==digest((path.parent/'RESULT.json').read_bytes())
    proof = read(root/'READY_REMOTE_CLOSURE.json')
    assert proof['all_actual_Git_block_member_whole_index_SHA'] and proof['release_id']==release
    rows = {row['name']:row for row in proof['assets']}
    index = verified_bytes(rows['ROUND.INDEX.json'])
    assert digest(index)==proof['index_sha256']
    if 'ROUND.PARTS.json' in rows:
        part_map = json.loads(verified_bytes(rows['ROUND.PARTS.json']))
        assert part_map['index']==rows['ROUND.INDEX.json'] and part_map['sha256']==proof['archive_sha256']
        archive = bytearray()
        for row in part_map['ordered_parts']:
            assert rows[row['name']]==row and row['offset']==len(archive)
            archive.extend(verified_bytes(row))
        assert len(archive)==part_map['bytes']
    else:
        archive = verified_bytes(rows['ROUND.tar.gz'])
    manifest = json.loads(index)
    assert len(archive)==manifest['bytes'] and digest(archive)==manifest['sha256']==proof['archive_sha256']
    offset=0
    for block in manifest['blocks']:
        assert offset==block['offset'] and digest(archive[offset:offset+block['bytes']])==block['sha256']
        offset+=block['bytes']
    assert offset==len(archive)
    members = {row['name']:row for row in manifest['members']}
    target = str(path.relative_to(R))
    local = signature(path)
    assert members[target]['sha256']==local['sha256'] and members[target]['bytes']==local['bytes']
    with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as chain:
        actual = chain.getmembers()
        assert {row.name for row in actual}==set(members) and len(actual)==len(manifest['members'])==len(members)
        for row in actual:
            assert row.isfile()
            raw = chain.extractfile(row).read()
            assert len(raw)==members[row.name]['bytes'] and digest(raw)==members[row.name]['sha256']
            if row.name==target:
                assert raw==path.read_bytes()
    return dict(identity=local,release_id=release,whole_sha256=digest(archive),index_sha256=digest(index),
                blocks=len(manifest['blocks']),members=len(members),read_unix=time.time())


def recheck_closed(root):
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    for owner in root.rglob('OWNED_CHILD.json'):
        assert read(owner.parent/'COMPLETION.json')['closed']
        identity = read(owner)
        proc = Path('/proc')/str(identity['pid'])/'stat'
        if identity['boot_id']==boot and proc.exists() and proc.read_text().rsplit(')',1)[1].split()[19]==str(identity['start_ticks']):
            raise ValueError('Historical Phase owner is still active')


def exclude_inputs():
    paths = {str((R/'runs'/('manual_dec01_priest_'+label+'_production')/RELATIVE).relative_to(R)) for label in RELEASES}
    for p in (R/'runs').glob('manual*/FROZEN_SOURCE_INPUTS.json.gz'):
        snap = load_snapshot(p)
        if paths.intersection(snap['files'],) or paths.intersection(snap['aliases']) or paths.intersection(v['target'] for v in snap['aliases'].values()):
            raise ValueError('Protected source dependency: '+str(p))
    from experiments.v2242_current_census_binding.census import raw_file
    import gzip
    inventory = R/'runs/v2181_combined_close_reservation/CLOSED_BAND_INVENTORY.json.gz'
    assert not paths.intersection(row['path'] for row in json.loads(gzip.decompress(raw_file(inventory)))['rows'])
    assert not paths.intersection(read(R/'runs/manual_dec01_memory_comparison/PROBE_SOURCE.json')['files'])
    return verify_inventory()


def main(action):
    assert os.sched_getaffinity(0)=={5}
    if action=='verify':
        OUT.mkdir(exist_ok=True)
        for label,release in RELEASES.items():
            path = OUT/(label+'.json')
            if not path.exists():
                row=inspect(label,release)
                save(path,enc(row))
                print(label,row['identity']['allocated'],flush=True)
    elif action=='clean':
        group=Group()
        try:
            inventory=exclude_inputs()
            rows=[read(OUT/(label+'.json')) for label in RELEASES]
            assert len({r['identity']['inode'] for r in rows})==len(rows)
            for label,row in zip(RELEASES,rows):
                root=R/'runs'/('manual_dec01_priest_'+label+'_production')
                recheck_closed(root)
                assert root/RELATIVE==R/row['identity']['path'] and signature(root/RELATIVE)==row['identity']
            save(OUT/'APPROVED_IDENTITIES.json',enc(dict(rows=rows,original_inventory=inventory)))
            for label,row in zip(RELEASES,rows):
                path=R/row['identity']['path']
                if signature(path)!=row['identity']:
                    raise ValueError('Capacity file identity changed')
                path.unlink()
                save(OUT/(label+'_DELETED.json'),enc(row['identity']))
            save(OUT/'RESULT.json',enc(dict(files=len(rows),allocated_bytes=sum(r['identity']['allocated'] for r in rows),
                 new_global_credit=0,formal_records_removed=0,current_inputs_removed=0)))
        finally:
            group.close()
    else:
        raise ValueError('Select verify or clean')


if __name__=='__main__':
    main(sys.argv[1])
