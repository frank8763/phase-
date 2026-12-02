"""Publish the four V1305 evidence archives from retained parts; evict transport copies."""
import io
import json
import os
from pathlib import Path
import tarfile

from experiments.manual_dec01_remaining.recover_publication import publish_fresh
from experiments.manual_dec02_stop_archive.close import enable_transport, read, save_same
from experiments.manual_dec02_stop_archive.disk import R, OUT, net, protected, get_bytes
from experiments.manual_dec02_stop_archive.readback import remove_verified
from experiments.manual_four_lane.publish_initializer_inputs import enc, save, signature
from experiments.manual_native_prediction_verification import publish_closed

ROOT=R/'runs/v1305_comparison_ablation_closure'
RECORD=R/'records/v1300_study_backup_20261118'
SCOPE=OUT/'v1305_restore_sync'


def run():
    assert os.sched_getaffinity(0)=={5}
    index=read(RECORD/'RECORD_INDEX.json')
    files=read(RECORD/'SOURCE_INVENTORY.json')['files']
    names=[RECORD/'RECORD_INDEX.json',RECORD/'SOURCE_INVENTORY.json',RECORD/'RESULT_SUMMARY.json']
    refs=protected()
    copies=[]
    verified=[]
    for spec in index['archives']:
        group=spec['group']
        parts=[]
        for block in spec['parts']:
            name=block['name']
            assert Path(name).name==name and name.startswith(group+'.tar.gz.part')
            path=ROOT/'transport'/group/name
            data=path.read_bytes()
            assert len(data)==block['bytes'] and net.sha(data)==block['sha256']
            parts.append(data)
            names.append(path)
            candidates=[(path,data),(ROOT/'readback'/name,data)]
            for p,expected in candidates:
                if p.is_file() and p.resolve()==p and str(p.relative_to(R)) not in refs:
                    local=p.read_bytes()
                    if local and expected.startswith(local):
                        copies.append((p,signature(p)))
        whole=b''.join(parts)
        assert net.sha(whole)==spec['archive_sha256'] and len(whole)==spec['archive_bytes']
        src={row['path']:row for row in files if row['group']==group}
        with tarfile.open(fileobj=io.BytesIO(whole),mode='r:gz') as stream:
            assert len(stream.getmembers())==spec['source_files']==len(src) and set(stream.getnames())==set(src)
            for item in stream:
                row=src[item.name]
                if row.get('kind')=='symlink':
                    assert item.issym() and item.linkname==row['target']
                    raw=item.linkname.encode()
                else:
                    assert item.isfile()
                    raw=stream.extractfile(item).read()
                assert len(raw)==row['bytes'] and net.sha(raw)==row['sha256']
        full_copy=ROOT/'readback'/(group+'.tar.gz')
        if full_copy.is_file() and full_copy.resolve()==full_copy and str(full_copy.relative_to(R)) not in refs:
            assert full_copy.read_bytes()==whole
            copies.append((full_copy,signature(full_copy)))
        verified.append(dict(group=group,sha256=net.sha(whole),members=len(src),bytes=len(whole)))
    assert len({p for p,_ in copies})==len(copies)
    inputs=OUT/'v1305_NESTED_VERIFICATION.json'
    save_same(inputs,enc(dict(archives=verified, originals_retained=True)))
    script=Path(__file__).resolve()
    paths=lambda rows:[str(p.relative_to(R)) for p in rows]
    enable_transport()
    token=net.run([str(net.GH),'auth','token']).stdout.decode().strip()
    original=publish_closed.asset_transfer
    def ranged(url,*,source=None,target=None):
        if target is None:
            return original(url,source=source)
        name=target.name.removeprefix('READBACK_')
        raw=(target.parent/name).read_bytes()
        asset=dict(id=int(url.split('?',1)[0].rsplit('/',1)[1]),size=len(raw),name=name)
        save(target,get_bytes(asset,token,raw))
    publish_closed.asset_transfer=ranged
    if not (SCOPE/'REMOTE_CLOSURE.json').is_file():
        publish_fresh(root=SCOPE,tag='phase-dec02-v1305-verified-restore',code=paths([script,inputs]),
            members=paths([script,inputs,*names]),summary=dict(commit_message='Archive V1305 four retained evidence groups',
            release_name='V1305 full restore of four evidence groups',release_body='All 142 indexed members across four groups, including original link text. Independent storage-only publication from retained bytes.'))
    receipt=read(SCOPE/'REMOTE_CLOSURE.json')
    assert receipt['all_actual_Git_block_member_whole_index_SHA'] and receipt['members']==len(names)+3
    assert all(signature(p)==s for p,s in copies)
    save_same(OUT/'v1305_TRANSPORT_VERIFIED.json',enc(dict(release=receipt['release_url'],checked=verified,copies=[s for _,s in copies])))
    print(remove_verified([p for p,_ in copies],'v1305_ARCHIVED_TRANSPORT'),flush=True)


if __name__=='__main__':
    run()
