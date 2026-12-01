"""Publish the already-built readiness evidence after a failure before publication."""

import json
import os
from pathlib import Path
import time

from experiments.manual_dec01_remaining.afternoon_peer import read, sha, sources
from experiments.manual_dec01_remaining.afternoon_stop import stopped
from experiments.manual_dec01_remaining.departure_archive_recovery import ready
from experiments.manual_dec01_remaining.departure_supervisor import REPO, ROOT
from experiments.manual_dec01_remaining.priest_departure import TRANSITION_ROOT
from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.manual_four_lane_batch.production_capacity import remaining_bound
from experiments.v2334_four_lane_io.entry_support import Group


def run():
    method = 'PRIEST'
    root = ROOT
    sync = root.with_name(root.name+'_ready_sync')
    prior = root/'PIPELINE_COMPLETION.json'
    error_log = root/'READY_ARCHIVE_CONSOLE.bin'
    closed = read(prior)
    transition = root.name==TRANSITION_ROOT
    refusal = b'ACTUAL_FRESH_READY_TAG_HTTP_404_REQUIRED' if transition else b'JSONDecodeError'
    if (os.sched_getaffinity(0) != {5} or sync.exists() or (root/'READY_REMOTE_CLOSURE.json').exists()
            or closed['stage'] != 'READY_ARCHIVE' or closed['formal_once'] is not False
            or closed['outcomes'] != {'capacity':True,'fixed_stop':True,'online':True}
            or refusal not in error_log.read_bytes()):
        raise ValueError('EXPECTED_FAILURE_BEFORE_READY_PUBLICATION_CLAIM')
    Group().close()
    core, files = sources(root,method)
    assert stopped(root)['passed'] and core['snapshot_sha256']==closed['snapshot_sha256']
    cert = root/'methods/PRIEST/CAPACITY_CERTIFICATE.json'
    qpath = root/'methods/PRIEST/SOURCE_QUALIFICATION.json'
    certificate, qual = read(cert), read(qpath)
    fixed = root/'qualification/PRIEST/actual/RESULT.json'
    owners = [root/k/'PRIEST' for k in ('online_qualification','capacity_qualification')]
    peer, load = [owner/'actual/RESULT.json' for owner in owners]
    for path in (peer,load):
        actual, completion = read(path), read(path.parents[1]/'COMPLETION.json')
        assert completion['passed'] and completion['result_sha256']==sha(path)
        assert actual['passed'] and actual['snapshot_sha256']==core['snapshot_sha256']
    capacity = read(load)
    assert capacity['queries']==11520 and capacity['original_frame_count']==23053
    assert capacity['record_reservation']==remaining_bound(method)==certificate['full_reserved_writer_limits']
    assert certificate['evidence_sha256']=={str(p.relative_to(REPO)):sha(p) for p in (fixed,peer,load)}
    assert qual['core_sha256']==sha(root/'SOURCE_FREEZE.json') and qual['passed'] is True
    assert qual['scientific_source_sha256']==certificate['actual_source_sha256']==core['scientific_source_sha256']
    assert set(qual['gates'])=={'complete_capture_lifecycle','model_initializer','original_replay',
                              'independent_auditor','full_runtime_source_closure','worst_case_capacity'}
    for gate in qual['gates'].values():
        assert gate['passed'] and gate['synthetic_only'] is False
        assert gate['evidence_sha256']==sha(REPO/gate['evidence_path'])
    helpers = [Path(__file__).resolve(),Path(__file__).with_name('departure_continue.py')]
    assert all(str(p.relative_to(REPO)) not in files for p in helpers)
    tracked = [*helpers,prior,cert,qpath,peer,load]
    evidence = tracked+[fixed,error_log,root/'RESULT_REMOTE_CLOSURE.json']
    evidence.extend(p for owner in owners for p in owner.rglob('*') if p.is_file() and not p.is_symlink())
    summary = dict(snapshot_sha256=core['snapshot_sha256'],actual_capacity_queries=capacity['queries'],
                   original_prepublication_failure_preserved=True,formal_starts=0,departure_started=False)
    kind = 'steering-transition' if transition else 'departure-straight'
    return publish_prepared(root,tag=f'phase-dec01-afternoon-priest-{kind}-ready-20261201',
                            code=tracked,members=evidence,summary=summary)


def publish_prepared(root, *, tag, code, members, summary):
    sync = root.with_name(root.name+'_ready_sync')
    if os.sched_getaffinity(0) != {5} or sync.exists() or (root/'READY_REMOTE_CLOSURE.json').exists():
        raise ValueError('FRESH_PARTITIONED_READY_CPU5_SCOPE')
    Group().close()
    payload = {str(p.relative_to(REPO)):p.read_bytes() for p in members}
    payload['RESULTS/ROUND_SUMMARY.json'] = enc(summary)
    transport.ARCHIVE = 'ROUND.tar.gz'
    archive,index = transport.package(payload)
    if 3*(len(archive)+len(index))+1024**2 > 272*1024**2:
        raise ValueError('READY_ARCHIVE_TRANSPORT_BOUND')
    repo='repos/'+transport.REPO
    for attempt in range(3):
        response=transport.run([str(transport.GH),'api','--include',
            repo+'/releases/tags/'+tag+'?phase_absence='+str(time.time_ns())],check=False)
        header=response.stdout.splitlines()[0].split() if response.stdout else ()
        if response.returncode and len(header)>=2 and header[0].startswith(b'HTTP/') and header[1]==b'404':
            break
        if not response.returncode:
            raise RuntimeError('READY_TAG_ALREADY_EXISTS')
        time.sleep(.5*(attempt+1))
    else:
        raise RuntimeError('ACTUAL_FRESH_READY_TAG_HTTP_404_REQUIRED')
    assert not transport.run(['git','diff','--cached','--name-only']).stdout.strip()
    parent=transport.run(['git','rev-parse','HEAD']).stdout.decode().strip()
    names=sorted(str(p.relative_to(REPO)) for p in code)
    changes=[]
    for name in names:
        previous=transport.run(['git','show','HEAD:'+name],check=False)
        if previous.returncode or previous.stdout!=payload[name]:
            changes.append(name)
    assert changes
    started=time.time()
    sync.mkdir()
    save(sync/'PUBLICATION_ONCE.json',enc(dict(parent=parent,tag=tag,started_unix=started,deadline_unix=started+900)))
    save(sync/'ROUND.tar.gz',archive)
    save(sync/'ROUND.INDEX.json',index)
    transport.run(['git','add','-f','--',*changes])
    assert set(transport.run(['git','diff','--cached','--name-only']).stdout.decode().splitlines())==set(changes)
    transport.run(['git','commit','-m','Archive verified PRIEST readiness'])
    commit=transport.run(['git','rev-parse','HEAD']).stdout.decode().strip()
    transport.run(['git','push','origin','HEAD:refs/heads/main'],timeout=30)
    assert transport.run(['git','ls-remote','--heads','origin','refs/heads/main'],timeout=5).stdout.decode().split()[0]==commit
    release=transport.api(repo+'/releases',value=dict(tag_name=tag,target_commitish=commit,
        name='PRIEST admission evidence',draft=False,prerelease=False,
        body='Same-source vehicle record, replay, independent audit, online reply, and worst-case prediction evidence. Use ROUND.PARTS.json to reconstruct.'))
    save(sync/'RELEASE_RESPONSE.json',enc(dict(id=release['id'],url=release['html_url'],commit=commit,tag=tag)))
    return ready(root)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True),flush=True)
