"""Transfer an idle host to the remaining queues without repeating a claim."""
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from experiments.manual_dec02_resume import relay
from experiments.manual_dec02_resume import queue as q
from experiments.manual_dec02_batch_repair.namespace import command


def prepare():
    from experiments.manual_four_lane.source_snapshot import load_snapshot
    from experiments.v2242_current_census_binding.census import verify_inventory
    from experiments.manual_dec02_resume.transport import install
    from experiments.manual_dec01_remaining.recover_publication import publish_fresh
    q.Group().close()
    q.night.verify_versions()
    assert not q.owned(relay.OLD/'ONCE.json')['live']
    assert not any(q.owned(p)['live'] for p in relay.OLD.glob('*.child.json'))
    assert q.batch.read(relay.OLD/'PRIEST_REMOTE_CLOSURE.json')['all_actual_Git_block_member_whole_index_SHA']
    sources={}
    for method,root in q.batch.roots().items():
        snap=load_snapshot(root/'FROZEN_SOURCE_INPUTS.json.gz')
        assert all(sha256((q.R/name).read_bytes()).hexdigest()==digest for name,digest in snap['files'].items())
        assert all(os.readlink(q.R/name)==row['link'] for name,row in snap['aliases'].items())
        assert all(not q.owned(p)['live'] for p in root.glob('**/OWNED_CHILD.json'))
        sources[method]=dict(snapshot_sha256=q.night.sha(root/'FROZEN_SOURCE_INPUTS.json.gz'),files=len(snap['files']))
    capacity=q.night.live_capacity(['PCBF','SCCR','PRIEST'])
    assert capacity['peak']<=q.batch.COMBINED_CAP
    status=q.batch.checkpoint('RELAY_PREFLIGHT',{})
    q.save(relay.OUT/'PREFLIGHT.json',q.encoded(dict(inventory=verify_inventory(),capacity=capacity,sources=sources,
        counts=status['counts'],registry_sha256=status['registry_sha256'],
        authorization=str((relay.OLD/'AUTHORIZATION.json').relative_to(q.R)),
        cutoff=q.night.CUTOFF,close=q.night.CLOSE,new_attempts_on_consumed_slots=0,
        qualification_repeats=0,PSF_preserved_audit_timeout=True)))
    selected=[Path(relay.__file__).resolve(),Path(__file__).resolve(),relay.OUT/'HANDOFF.json',relay.OUT/'PREFLIGHT.json',
              relay.OLD/'PRIEST_RESULT.json',relay.OLD/'PRIEST_REMOTE_CLOSURE.json']
    names=[str(p.relative_to(q.R)) for p in selected]
    install()
    proof=publish_fresh(root=relay.OUT/'host_sync',tag='phase-dec02-remaining-relay-host',code=names,members=names,
        summary=dict(commit_message='Continue frozen Phase queues after verified archive recovery',
            release_name='Remaining Phase queue host',release_body='Host handoff only. Same frozen numerical sources and task registry; no repeated qualification or consumed assignment.'))
    q.save(relay.OUT/'HOST_REMOTE_CLOSURE.json',q.encoded(proof))


def handoff():
    assert not relay.OUT.exists()
    q.Group().close()
    old=q.owned(relay.OLD/'ONCE.json')
    assert old['live'] and old['cpu']==[5]
    proc=Path('/proc')/str(old['pid'])
    assert proc.joinpath('stat').read_text().rsplit(')',1)[1].split()[0]=='T'
    for path in relay.OLD.glob('*.child.json'):
        row=q.owned(path)
        if row['live']:
            assert (Path('/proc')/str(row['pid'])/'stat').read_text().rsplit(')',1)[1].split()[0]=='Z'
    assert (relay.OLD/'PRIEST_RESULT.json').is_file()
    assert q.batch.read(relay.OLD/'PRIEST_REMOTE_CLOSURE.json')['all_actual_Git_block_member_whole_index_SHA']
    relay.OUT.mkdir()
    q.save(relay.OUT/'HANDOFF.json',q.encoded(dict(old_owner=old,verified_idle_locks=True,
        priest_child_finished=True,reason='Resume eligible PCBF after transport-only failure; preserve PSF audit censor',
        time_unix=time.time(),numerical_sources_unchanged=True)))
    # Every actual child and publisher has already exited; only the suspended
    # Python scheduler remains. No running model is signalled here.
    os.kill(old['pid'],signal.SIGTERM)
    os.kill(old['pid'],signal.SIGCONT)
    for _ in range(50):
        state=subprocess.run(['systemctl','--user','show','phase-dec02-batch.service','-p','ActiveState','--value'],capture_output=True,text=True)
        if state.stdout.strip() in ('','inactive','failed'):break
        time.sleep(.2)
    else:raise RuntimeError('Previous host still active')
    q.save(relay.OLD/'HOST_HANDOFF.json',q.encoded(dict(to=str(relay.OUT.relative_to(q.R)),
        old_owner=old,actual_children_signalled=0,time_unix=time.time())))


def launch():
    state=subprocess.run(['systemctl','--user','show','phase-dec02-batch.service','-p','ActiveState','--value'],capture_output=True,text=True)
    assert state.stdout.strip() in ('','inactive','failed')
    assert not (relay.OUT/'ONCE.json').exists()
    subprocess.run(command(['-m','experiments.manual_dec02_resume.relay_launch','prepare']),check=True)
    args=['systemd-run','--user','--no-block','--collect','--unit=phase-dec02-batch.service',
        '--property=Type=exec','--property=KillMode=mixed','--property=TimeoutStopSec=30s',
        '--property=CPUAffinity=5','--property=Nice=19','--property=MemoryMax=8G','--property=MemorySwapMax=0',
        '--property=RuntimeMaxSec='+str(int(q.batch.read(relay.OUT/'PREFLIGHT.json')['close']-time.time())),
        '--property=WorkingDirectory='+str(q.R),'--property=StandardOutput=append:'+str(relay.OUT/'SERVICE_CONSOLE.bin'),
        '--property=StandardError=inherit']
    env=dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
        NUMEXPR_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='',MUJOCO_GL='osmesa',JAX_ENABLE_X64='1',JAX_PLATFORMS='cpu',JAX_ENABLE_COMPILATION_CACHE='false')
    args.extend('--setenv='+key+'='+value for key,value in env.items())
    subprocess.run([*args,'/usr/bin/aa-exec','-p','chatgpt','--',*command(['-m',relay.MODULE,'run'])],check=True,timeout=20)


if __name__=='__main__':
    assert os.sched_getaffinity(0)=={5}
    operation,=sys.argv[1:]
    if operation=='handoff':handoff()
    elif operation=='prepare':prepare()
    elif operation=='launch':launch()
    else:raise ValueError(operation)
