"""Once-only actual recovery of the NEW initializer input scope.

This publishes input bytes; it never marks model/runtime/replay/audit gates
passed. Previous closed publications are not queried or modified. All raw
inputs/anchors and rejected preflight records stay local. Only transport
copies can be removed, after exact actual remote recovery.
"""
import base64
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time
import urllib.parse

R=Path(__file__).resolve().parents[2]
ROOT=R/'runs/manual_overnight_source_scope'
OUT=R/'runs/manual_overnight_source_sync'
HERE=Path(__file__).resolve().parent
GH=R/'tools/phase_storage_20261107/vendor/gh'
REPO='frank8763/phase-'
TAG='phase-manual-initializer-source-20261129'
H=R/'runs/v2152_weekend_research_program/LATEST_HANDOFF.md'
ARCHIVE='INITIALIZER_SOURCE_INPUTS.tar.gz'
INDEX='INITIALIZER_SOURCE_INPUTS.INDEX.json'
EXTRA_EVIDENCE=[]
sha=lambda b:hashlib.sha256(b).hexdigest()
enc=lambda d:(json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def run(args,*,data=None,timeout=30,check=True):
    p=subprocess.run(args,cwd=R,input=data,capture_output=True,timeout=timeout)
    if check and p.returncode:raise RuntimeError(dict(command=args[:3],code=p.returncode,stderr=p.stderr.decode(errors='replace')[:2000]))
    return p


def save(p,b):
    with p.open('xb')as f:
        if f.write(b)!=len(b):raise OSError('SHORT_WRITE')
        f.flush();os.fsync(f.fileno())


def handoff(d):
    b=b'# Fresh initializer input recovery; no algorithm admission\n\n'+enc(d)
    before=H.stat().st_blocks*512
    if len(b)>4096:raise ValueError('HANDOFF_ONE_EXISTING_BLOCK')
    with H.open('wb')as f:f.write(b);f.flush();os.fsync(f.fileno())
    assert H.stat().st_blocks*512<=before


def api(route,value=None):
    args=[str(GH),'api',route]
    if value is not None:args+=['--method','POST','--input','-']
    return json.loads(run(args,data=enc(value)if value is not None else None,timeout=40).stdout)


def asset_transfer(url,*,source=None,target=None):
    token=run([str(GH),'auth','token']).stdout.decode().strip()
    cfg=('header = '+json.dumps('Authorization: Bearer '+token)+'\n').encode()
    args=['curl','--fail-with-body','--silent','--show-error','--location',
          '--ipv4','--http1.1','--tlsv1.2','--tls-max','1.2','--max-time','90',
          '--config','-','--url',url]
    if source is not None:
        args+=['--request','POST','--header','Content-Type: application/octet-stream',
               '--data-binary','@'+str(source)]
    else:args+=['--header','Accept: application/octet-stream','--output',str(target)]
    return run(args,data=cfg,timeout=95).stdout


def signature(p):
    s=p.lstat()
    if p.is_symlink()or not p.is_file()or s.st_nlink!=1:raise ValueError('EXACT_TRANSPORT_REGULAR_IDENTITY')
    return dict(path=str(p.relative_to(R)),device=s.st_dev,inode=s.st_ino,
        bytes=s.st_size,mtime_ns=s.st_mtime_ns,allocated=s.st_blocks*512,sha256=sha(p.read_bytes()))


def main():
    if os.sched_getaffinity(0)!={5}:raise ValueError('CPU5_SERIAL_IO')
    if OUT.exists()or(ROOT/'ACTUAL_INPUT_RECOVERY.json').exists():raise ValueError('NO_DUPLICATE_SOURCE_PUBLICATION')
    c=json.loads((R/'CURRENT_EXPERIMENT.json').read_bytes())['manual_overnight_group_20261129']
    rows=c['inactive_guard_build']
    if {x['method']for x in rows}!={'PSF','PCBF','SCCR'}or not all(x['inactive_build_passed']and not x['numeric_imports']for x in rows):
        raise ValueError('ALL_CHEAP_METHOD_GUARD_BUILDS_BEFORE_PUBLICATION')
    if run(['git','diff','--cached','--name-only']).stdout.strip():raise ValueError('FOREIGN_STAGED_INDEX')
    parent=run(['git','rev-parse','HEAD']).stdout.decode().strip()
    if parent!=EXPECTED_PARENT:raise ValueError('HEAD_CHANGED')
    absent=run([str(GH),'api','repos/'+REPO+'/releases/tags/'+TAG],check=False)
    if absent.returncode==0 or json.loads(absent.stdout).get('status')!='404':raise ValueError('NEW_RELEASE_NOT_ABSENT')
    from experiments.manual_four_lane.source_snapshot import load_snapshot
    raw=(ROOT/'FROZEN_SOURCE_INPUTS.json.gz').read_bytes();snapshot=load_snapshot(ROOT/'FROZEN_SOURCE_INPUTS.json.gz')
    members={}
    for n,h in snapshot['files'].items():
        b=(R/n).read_bytes()
        if sha(b)!=h:raise ValueError('SOURCE_CHANGED_BEFORE_PUBLISH:'+n)
        members[n]=b
    for n,v in snapshot['aliases'].items():
        p=R/n
        if not p.is_symlink()or os.readlink(p)!=v['link']or p.resolve()!=R/v['target']:
            raise ValueError('SOURCE_ALIAS_CHANGED')
        members['SOURCE_ALIAS_TEXTS/'+n]=v['link'].encode()
    code=[R/x[3:]for x in run(['git','status','--porcelain','--','experiments/manual_four_lane']).stdout.decode().splitlines()]
    if any(not p.is_file()or p.parent!=HERE for p in code):raise ValueError('EXPLICIT_NEW_CODE_FILES_ONLY')
    if sum(p.stat().st_blocks*512 for p in code)>c['source_precharge_bytes']:raise ValueError('SOURCE_CODE_PREHOLD')
    metadata=[p for p in ROOT.rglob('*')if p.is_file()]
    for p in EXTRA_EVIDENCE:
        if p.is_symlink()or '..'in p.parts or not p.resolve().is_relative_to(R/'runs'):
            raise ValueError('PHASE_ONLY_EXPLICIT_EVIDENCE')
        metadata.extend([p]if p.is_file()else(q for q in p.rglob('*')if q.is_file()))
    # Actual first-failure rows are causal inputs to this repair, not a
    # recursive reseal of the previously closed input publication.
    if ROOT.name=='manual_resource_pipe_source':
        metadata.extend(p for p in (R/'runs/manual_overnight_source_scope/qualification').rglob('*')if p.is_file())
        metadata.extend(p for p in (R/'runs/manual_resource_console_io').rglob('*')if p.is_file())
    if sum(p.lstat().st_blocks*512 for p in [ROOT,*ROOT.rglob('*')])>c['source_metadata_precharge_bytes']:
        raise ValueError('SOURCE_METADATA_PREHOLD')
    started=time.time();proof=dict(scope='NEW_ACTUAL_INITIALIZER_INPUT_RECOVERY_ONLY',claims='',
        original_IO_start=started,original_IO_deadline=started+900,parent=parent,
        snapshot_sha256=sha(raw),algorithm_starts=0,formal48=0,source_qualified=False,new_global_credit=0)
    OUT.mkdir();save(OUT/'PUBLICATION_ONCE.json',enc(proof));handoff(proof)
    selected=sorted(set(code+metadata+[R/'CURRENT_EXPERIMENT.json',R/'RESEARCH_STATUS.md',H]))
    git_expected={str(p.relative_to(R)):(os.readlink(p).encode()if p.is_symlink()else p.read_bytes())for p in selected}
    for p in selected:members[str(p.relative_to(R))]=p.read_bytes()
    archive=io.BytesIO()
    with gzip.GzipFile(fileobj=archive,mode='wb',mtime=0)as gz:
        with tarfile.open(fileobj=gz,mode='w')as tf:
            for n,b in sorted(members.items()):
                t=tarfile.TarInfo(n);t.size=len(b);t.mtime=0;t.mode=0o644;tf.addfile(t,io.BytesIO(b))
    ab=archive.getvalue();bs=1024**2
    index=enc(dict(archive=ARCHIVE,bytes=len(ab),sha256=sha(ab),
        members=[dict(name=n,bytes=len(b),sha256=sha(b))for n,b in sorted(members.items())],
        blocks=[dict(offset=i,bytes=len(ab[i:i+bs]),sha256=sha(ab[i:i+bs]))for i in range(0,len(ab),bs)]))
    if 2*(len(ab)+len(index))+1048576>272*1024**2:raise ValueError('SERIAL_IO272MIB_EXCEEDED')
    save(OUT/ARCHIVE,ab);save(OUT/INDEX,index)
    names=[str(p.relative_to(R))for p in selected]
    expected_changes=set()
    for n in names:
        previous=run(['git','show','HEAD:'+n],check=False)
        if previous.returncode or previous.stdout!=git_expected[n]:expected_changes.add(n)
    run(['git','add','-f','--',*names])
    if set(run(['git','diff','--cached','--name-only']).stdout.decode().splitlines())!=expected_changes:raise ValueError('EXPLICIT_GIT_INDEX')
    run(['git','commit','-m','Freeze recovered complete candidate inputs for zero-native initializer qualification'])
    commit=run(['git','rev-parse','HEAD']).stdout.decode().strip();proof.update(commit=commit,claims='SC');handoff(proof)
    branch=run(['git','symbolic-ref','--short','HEAD']).stdout.decode().strip()
    run(['git','push','origin','HEAD:refs/heads/'+branch],timeout=30);proof['claims']='SCP';handoff(proof)
    remote=run(['git','ls-remote','--heads','origin','refs/heads/'+branch],timeout=5).stdout.decode().split()
    if not remote or remote[0]!=commit:raise ValueError('REMOTE_REF_NOT_EXACT')
    gitrows=[]
    for n in names:
        oid=run(['git','rev-parse',commit+':'+n]).stdout.decode().strip()
        v=api('repos/'+REPO+'/git/blobs/'+oid);b=base64.b64decode(v['content'])
        if v['encoding']!='base64'or v['size']!=len(git_expected[n])or b!=git_expected[n]:raise ValueError('REMOTE_GIT_BYTES:'+n)
        gitrows.append(dict(path=n,oid=oid,bytes=len(b),sha256=sha(b)))
    proof.update(actual_remote_Git_blobs=len(gitrows));handoff(proof)
    if time.time()>=started+900:raise TimeoutError('ORIGINAL_IO_DEADLINE')
    release=api('repos/'+REPO+'/releases',dict(tag_name=TAG,target_commitish=commit,
        name='Fresh initializer source inputs; algorithms not started',draft=False,prerelease=False,
        body='Actual source input bytes and preserved preflight failures. No model/runtime/replay/audit qualification is granted; algorithms/formal tasks remain0/48.'))
    proof.update(release_id=release['id'],release_url=release['html_url'],claims='SCPR');handoff(proof)
    assets=[]
    for n in [ARCHIVE,INDEX]:
        p=OUT/n;url=release['upload_url'].split('{',1)[0]+'?name='+urllib.parse.quote(n)
        try:a=json.loads(asset_transfer(url,source=p))
        except BaseException:
            # Reconcile a lost response, never upload an uncertain asset twice.
            matches=[a for a in api('repos/'+REPO+'/releases/'+str(release['id'])+'/assets')if a['name']==n and a['size']==p.stat().st_size]
            if len(matches)!=1:raise
            a=matches[0]
        if a['name']!=n or a['size']!=p.stat().st_size:raise ValueError('UPLOAD_IDENTITY')
        assets.append(a)
    proof.update(assets=[dict(name=a['name'],id=a['id'],bytes=a['size'])for a in assets],claims='SCPRA');handoff(proof)
    returned=[]
    for a in assets:
        p=OUT/('READBACK_'+a['name']);asset_transfer('https://api.github.com/repos/'+REPO+'/releases/assets/'+str(a['id']),target=p);returned.append(p)
    actual=returned[0].read_bytes();actualindex=returned[1].read_bytes()
    if actual!=ab or actualindex!=index:raise ValueError('ACTUAL_REMOTE_WHOLE_INDEX_BYTES')
    ix=json.loads(actualindex)
    for block in ix['blocks']:
        b=actual[block['offset']:block['offset']+block['bytes']]
        if len(b)!=block['bytes']or sha(b)!=block['sha256']:raise ValueError('ACTUAL_REMOTE_BLOCK_SHA')
    with tarfile.open(fileobj=io.BytesIO(actual),mode='r:gz')as tf:
        rows=tf.getmembers()
        if len(rows)!=len(members)or {p.name for p in rows}!=set(members):raise ValueError('ACTUAL_MEMBER_SET')
        for p in rows:
            if not p.isfile()or tf.extractfile(p).read()!=members[p.name]:raise ValueError('ACTUAL_REMOTE_MEMBER_BYTES:'+p.name)
    if time.time()>=started+900:raise TimeoutError('ORIGINAL_IO_DEADLINE')
    from experiments.v2334_four_lane_io.entry_support import Group
    g=Group();g.close()
    proof.update(claims='SCPRAI',every_actual_remote_block_member_whole_index_SHA=True,
        archive_sha256=sha(actual),index_sha256=sha(actualindex),actual_source_files=len(snapshot['files']),
        members=len(members),blocks=len(ix['blocks']),git_bytes_sha256=sha(enc(gitrows)),
        external_environment_remotely_restored=False,closed_unix=time.time())
    # Receipt before any unlink, then exact SHA-size-mtime-device-inode checks.
    save(ROOT/'ACTUAL_INPUT_RECOVERY.json',enc(proof))
    candidates=[OUT/ARCHIVE,OUT/INDEX,*returned];identities=[signature(p)for p in candidates]
    save(OUT/'VERIFIED_CLEANUP_IDENTITIES.json',enc(identities))
    for p,expected in zip(candidates,identities):
        if signature(p)!=expected:raise ValueError('TRANSPORT_CHANGED_BEFORE_UNLINK')
        p.unlink()
    proof.update(claims='SCPRAID',exact_transport_copies_deleted=len(candidates),
        reclaimed_allocated_bytes=sum(x['allocated']for x in identities),late_checkpoint_LOCAL_not_recursive=True)
    save(OUT/'REMOTE_CLOSURE.json',enc(proof));handoff(proof)
    current=json.loads((R/'CURRENT_EXPERIMENT.json').read_bytes());v=current['manual_overnight_group_20261129'];v.update(publication='INPUT_BYTES_REMOTE_VERIFIED_NOT_QUALIFIED',input_recovery=proof,latest_checkpoint_unix=time.time());(R/'CURRENT_EXPERIMENT.json').write_bytes(enc(current))
    with(R/'RESEARCH_STATUS.md').open('a')as f:f.write('\nNEW INITIALIZER INPUT RECOVERY CLOSED: '+json.dumps(proof,sort_keys=True)+'\n')
    print(json.dumps(proof,sort_keys=True))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source-root',type=Path,default=ROOT);p.add_argument('--sync-root',type=Path,default=OUT);p.add_argument('--tag',default=TAG);p.add_argument('--parent',default='6bf14fc45882c124c39907adaf514e68213f222c')
    p.add_argument('--include-evidence',type=Path,action='append',default=[])
    a=p.parse_args();ROOT=a.source_root.absolute();OUT=a.sync_root.absolute();TAG=a.tag;EXPECTED_PARENT=a.parent;EXTRA_EVIDENCE=[q.absolute()for q in a.include_evidence]
    if any(x.is_symlink()or '..'in x.parts or not x.is_relative_to(R/'runs')for x in [ROOT,OUT])or not TAG.startswith('phase-manual-'):
        raise ValueError('NEW_PHASE_SOURCE_PUBLICATION_ONLY')
    main()
