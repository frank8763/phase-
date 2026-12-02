"""Wait for the live three-lane wave, archive it, then admit authorized PSF.

Only the old host scheduler is suspended. The existing group owner and every
actual worker retain their original deadlines, locks, CPU and shutdown path.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from experiments.manual_dec02_resume import four, relay, queue as q
from experiments.manual_dec02_resume.psf_timeout_policy import regression
from experiments.manual_dec02_batch_repair.namespace import command

CURRENT=q.R/'runs/manual_dec02_resume_relay'
OUT=four.OUT
MODULE='experiments.manual_dec02_resume.four_handoff'


def finished(path):
    row=q.owned(path)
    if not row['live']:return True
    stat=Path('/proc')/str(row['pid'])/'stat'
    return stat.read_text().rsplit(')',1)[1].split()[0]=='Z'


def prepare():
    from experiments.manual_four_lane.source_snapshot import load_snapshot
    from experiments.v2242_current_census_binding.census import verify_inventory
    from experiments.manual_dec02_resume.transport import install
    from experiments.manual_dec01_remaining.recover_publication import publish_fresh
    q.Group().close()
    q.night.verify_versions()
    assert not q.owned(CURRENT/'ONCE.json')['live']
    sources={}
    for method,root in q.batch.roots().items():
        snap=load_snapshot(root/'FROZEN_SOURCE_INPUTS.json.gz')
        assert all(sha256((q.R/name).read_bytes()).hexdigest()==digest for name,digest in snap['files'].items())
        assert all(os.readlink(q.R/name)==row['link'] for name,row in snap['aliases'].items())
        assert all(not q.owned(p)['live'] for p in root.glob('**/OWNED_CHILD.json'))
        sources[method]=dict(snapshot_sha256=q.night.sha(root/'FROZEN_SOURCE_INPUTS.json.gz'),files=len(snap['files']))
    capacity=q.night.live_capacity(['PSF','PCBF','SCCR','PRIEST'])
    assert capacity['peak']<=q.batch.COMBINED_CAP
    q.save(OUT/'PREFLIGHT.json',q.encoded(dict(inventory=verify_inventory(),capacity=capacity,sources=sources,
        registry_sha256=q.night.sha(q.night.REGISTRY),cutoff=q.night.CUTOFF,close=q.night.CLOSE)))
    names=[str(p.relative_to(q.R)) for p in [
        Path(__file__).resolve(),Path(four.__file__).resolve(),
        q.R/'experiments/manual_dec02_resume/psf_timeout_policy.py',
        q.R/'experiments/manual_dec02_resume/saved_decode_probe.py',
        q.R/'runs/manual_dec02_resume_diagnosis/SAVED_DECODER_COMPARISON.json',
        OUT/'AUTHORIZATION.json',OUT/'POLICY_REGRESSION.json',OUT/'HANDOFF.json',OUT/'PREFLIGHT.json']]
    install()
    proof=publish_fresh(root=OUT/'host_sync',tag='phase-dec02-four-authorized-continuation-host',code=names,members=names,
        summary=dict(commit_message='Continue authorized PSF unused slots with unchanged audits and four CPU queues',
            release_name='Four-method authorized remaining queues',
            release_body='Explicit PSF timeout continuation exception only. No numerical source, audit deadline, safety threshold or result classification changed.'))
    q.save(OUT/'HOST_REMOTE_CLOSURE.json',q.encoded(proof))


def launch():
    assert not (OUT/'ONCE.json').exists()
    state=subprocess.run(['systemctl','--user','show','phase-dec02-batch.service','-p','ActiveState','--value'],capture_output=True,text=True)
    assert state.stdout.strip() in ('','inactive','failed')
    args=['systemd-run','--user','--no-block','--collect','--unit=phase-dec02-batch.service',
        '--property=Type=exec','--property=KillMode=mixed','--property=TimeoutStopSec=30s',
        '--property=CPUAffinity=5','--property=Nice=19','--property=MemoryMax=8G','--property=MemorySwapMax=0',
        '--property=RuntimeMaxSec='+str(int(q.night.CLOSE-time.time())),
        '--property=WorkingDirectory='+str(q.R),'--property=StandardOutput=append:'+str(OUT/'SERVICE_CONSOLE.bin'),
        '--property=StandardError=inherit']
    env=dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
        NUMEXPR_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='',MUJOCO_GL='osmesa',JAX_ENABLE_X64='1',JAX_PLATFORMS='cpu',JAX_ENABLE_COMPILATION_CACHE='false')
    args.extend('--setenv='+k+'='+v for k,v in env.items())
    # systemd executes this entry in the original host view; it verifies and
    # enters the existing immutable source overlay before running the queue.
    subprocess.run([*args,'/usr/bin/aa-exec','-p','chatgpt','--',sys.executable,'-B','-m',MODULE,'service_entry'],check=True,timeout=20)


def coordinate():
    assert os.sched_getaffinity(0)=={5}
    assert not (OUT/'COORDINATOR_ONCE.json').exists()
    assert q.batch.read(OUT/'AUTHORIZATION.json')['PSF_unused_04_to_12_explicitly_authorized']
    q.night.verify_versions()
    old=q.owned(CURRENT/'ONCE.json')
    assert old['live'] and old['cpu']==[5]
    state=q.batch.read(CURRENT/'LATEST_CHECKPOINT.json')
    assert state['stage']=='wave_01'
    wave=CURRENT/'wave_01.child.json'
    assignments=q.batch.read(CURRENT/'WAVE_01_RESERVATION.json')['assignments']
    assert set(assignments)=={'PCBF','SCCR','PRIEST'}
    q.save(OUT/'COORDINATOR_ONCE.json',q.encoded(dict(q.identity(os.getpid()),old_host=old,
        current_wave=str(wave.relative_to(q.R)),assignments=assignments,close=q.night.CLOSE)))
    suspended=False
    handed=False
    try:
        assert q.owned(CURRENT/'ONCE.json')==old
        os.kill(old['pid'],signal.SIGSTOP)
        suspended=True
        latest=0
        while not finished(wave):
            if time.time()>=q.night.CLOSE:
                raise TimeoutError('ORIGINAL_CLOSE_NO_NEW_WINDOW')
            if time.monotonic()-latest>=240:
                report=q.batch.checkpoint('LIVE_THREE_LANES_PSF_AUTHORIZED_NEXT_WAVE',{})
                report.update(PSF_queued_unused_tasks=list(q.night.IDS[3:]),
                    unchanged_live_group_owner=q.batch.read(wave))
                q.batch.replace(OUT/'HANDOFF_PROGRESS.json',report)
                data=q.batch.read(q.R/'CURRENT_EXPERIMENT.json')
                data['status']='THREE_LANES_RUNNING_PSF_AUTHORIZED_NEXT_WAVE'
                data['dec02_resume']=dict(checkpoint=str((OUT/'HANDOFF_PROGRESS.json').relative_to(q.R)),
                    checked=report['checked'],counts=report['counts'],PSF='queued batch02_04–12')
                q.batch.replace(q.R/'CURRENT_EXPERIMENT.json',data)
                (q.R/'runs/v2152_weekend_research_program/LATEST_HANDOFF.md').write_text(
                    '# Phase three lanes running; PSF joins next wave\n\n'+json.dumps(data['dec02_resume'])+'\n')
                latest=time.monotonic()
            time.sleep(2)
        q.Group().close()
        # Close all three existing results before releasing this wave's host.
        for method,task in assignments.items():
            owner=q.batch.roots()[method]/'assignments'/method/task
            assert (owner/'COMPLETION.json').is_file(),(method,task)
            with (OUT/f'close_{method}_{task}.bin').open('xb') as stream:
                child=subprocess.Popen([sys.executable,'-B','-m',four.MODULE,'archive',method,task],
                    cwd=q.R,stdout=stream,stderr=subprocess.STDOUT,env=dict(os.environ))
                q.save(OUT/f'close_{method}_{task}.child.json',q.encoded(q.identity(child.pid)))
                assert child.wait()==0,('ARCHIVE_FAILED',method,task)
                stream.flush();os.fsync(stream.fileno())
        assert all(finished(p) for p in CURRENT.glob('*.child.json'))
        q.Group().close()
        q.save(OUT/'HANDOFF.json',q.encoded(dict(old_host=old,actual_children_signalled=0,
            assignments_closed_and_archived=assignments,old_results_preserved=True,time_unix=time.time())))
        os.kill(old['pid'],signal.SIGTERM)
        os.kill(old['pid'],signal.SIGCONT)
        suspended=False
        for _ in range(100):
            if not q.owned(CURRENT/'ONCE.json')['live']:break
            time.sleep(.1)
        else:raise RuntimeError('OLD_HOST_NOT_EXITED')
        q.save(CURRENT/'HOST_HANDOFF.json',q.encoded(dict(to=str(OUT.relative_to(q.R)),
            time_unix=time.time(),actual_children_signalled=0)))
        handed=True
        prepare()
        launch()
        q.save(OUT/'COORDINATOR_COMPLETION.json',q.encoded(dict(launched=True,time_unix=time.time())))
    except BaseException as error:
        q.save(OUT/'COORDINATOR_ERROR.json',q.encoded(dict(error=repr(error),handed=handed,time_unix=time.time())))
        raise
    finally:
        if suspended and q.owned(CURRENT/'ONCE.json')['live']:
            os.kill(old['pid'],signal.SIGCONT)


if __name__=='__main__':
    operation,=sys.argv[1:]
    if operation=='coordinate':coordinate()
    elif operation=='service_entry':
        args=command(['-m',four.MODULE,'run']);os.execvp(args[0],args)
    else:raise ValueError(operation)
