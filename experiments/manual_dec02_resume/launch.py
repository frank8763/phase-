"""Publish and launch the authorized remaining batch in an independent user service."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from experiments.manual_dec02_batch_repair.namespace import R, command, encoded, save

OUT = R/'runs/manual_dec02_resume'
HERE = Path(__file__).resolve().parent
PYTHON = '/home/linghu/miniconda3/envs/mk_mujoco/bin/python'


def prepare():
    from experiments.manual_dec01_memory import night
    from experiments.manual_dec02_batch_repair import supervisor as batch
    from experiments.manual_dec02_monitor.checkpoint import owned
    from experiments.manual_dec02_resume.transport import install
    from experiments.manual_four_lane.source_snapshot import load_snapshot
    from experiments.manual_dec01_remaining.recover_publication import publish_fresh
    from experiments.v2242_current_census_binding.census import verify_inventory
    from experiments.v2334_four_lane_io.entry_support import Group
    Group().close()
    night.verify_versions()
    assert time.time()<night.CUTOFF and time.time()+5410<night.CLOSE
    assert not any(owned(p)['live'] for p in batch.OUT.glob('*.child.json'))
    sources={}
    for method,root in batch.roots().items():
        snapshot=load_snapshot(root/'FROZEN_SOURCE_INPUTS.json.gz')
        assert all(sha256((R/name).read_bytes()).hexdigest()==digest for name,digest in snapshot['files'].items())
        assert all(os.readlink(R/name)==row['link'] for name,row in snapshot['aliases'].items())
        sources[method]=dict(files=len(snapshot['files']),snapshot_sha256=night.sha(root/'FROZEN_SOURCE_INPUTS.json.gz'))
        assert all(not owned(p)['live'] for p in root.glob('**/OWNED_CHILD.json'))
    inventory=verify_inventory()
    topology={cpu:(Path('/sys/devices/system/cpu')/f'cpu{cpu}/topology/thread_siblings_list').read_text().strip()
              for cpu in range(6)}
    forbidden=set(json.loads((batch.OUT/'TASKS_METHODS_LOCKED.json').read_bytes())['stage_cpus_reserved'])
    for siblings in topology.values():
        numbers=set()
        for part in siblings.split(','):
            bounds=[int(x) for x in part.split('-')]
            numbers.update(range(bounds[0],bounds[-1]+1))
        assert not numbers.intersection(forbidden)
    capacity=night.live_capacity(['PSF','PCBF','SCCR','PRIEST'])
    assert capacity['peak']<=batch.COMBINED_CAP
    authority=dict(user_request='继续将实验推进，将剩下的跑出来；授权接续三个未用阶段',
        priest_unused_stages_explicitly_authorized=True,priest_stages=['online','capacity','departure'],
        remaining_formal=44,previous_closed=4,registry_sha256=night.sha(night.REGISTRY),
        cutoff=night.CUTOFF,close=night.CLOSE,calendar_basis='Continue existing December 3 07:00 / 09:00 boundary',
        new_numerical_attempts_on_consumed_slots=0,cpu_by_method=night.LANES,
        combined_cap_bytes=batch.COMBINED_CAP,source_versions=sources,
        existing_stop_failure='runs/manual_dec02_batch_priest/NIGHT_QUALIFICATION.json')
    save(OUT/'AUTHORIZATION.json',encoded(authority))
    save(OUT/'PREFLIGHT.json',encoded(dict(inventory=inventory,capacity=capacity,topology=topology,owned_children_live=0)))
    names=[str(p.relative_to(R)) for p in [*HERE.glob('*.py'),OUT/'AUTHORIZATION.json',OUT/'PREFLIGHT.json']]
    install()
    receipt=publish_fresh(root=OUT/'host_sync',tag='phase-dec02-authorized-remaining-host',code=names,members=names,
        summary=dict(commit_message='Resume authorized unused Phase task slots and PRIEST stages',
            release_name='Phase remaining-task continuation',release_body='Original four frozen methods and matched registry. Independent bounded service, verified transport readback and preserved completed slots.'))
    save(OUT/'HOST_REMOTE_CLOSURE.json',encoded(receipt))


def launch():
    status=subprocess.run(['systemctl','--user','show','phase-dec02-batch.service','-p','ActiveState','--value'],capture_output=True,text=True)
    assert status.stdout.strip() in ('','inactive','failed')
    assert not (OUT/'ONCE.json').exists()
    subprocess.run(command(['-m','experiments.manual_dec02_resume.launch','prepare']),check=True)
    authority=json.loads((OUT/'AUTHORIZATION.json').read_bytes())
    args=['systemd-run','--user','--no-block','--collect','--unit=phase-dec02-batch.service',
        '--property=Type=exec','--property=KillMode=mixed','--property=TimeoutStopSec=30s',
        '--property=CPUAffinity=5','--property=Nice=19','--property=MemoryMax=8G','--property=MemorySwapMax=0',
        '--property=RuntimeMaxSec='+str(int(authority['close']-time.time())),
        '--property=WorkingDirectory='+str(R),'--property=StandardOutput=append:'+str(OUT/'SERVICE_CONSOLE.bin'),
        '--property=StandardError=inherit']
    env=dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
        NUMEXPR_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='',MUJOCO_GL='osmesa',JAX_ENABLE_X64='1',JAX_PLATFORMS='cpu',
        JAX_ENABLE_COMPILATION_CACHE='false')
    args.extend('--setenv='+key+'='+value for key,value in env.items())
    subprocess.run([*args,'/usr/bin/aa-exec','-p','chatgpt','--',
        *command(['-m','experiments.manual_dec02_resume.queue','run'])],check=True,timeout=20)


if __name__=='__main__':
    assert os.sched_getaffinity(0)=={5}
    if sys.argv[1:] == ['prepare']:
        prepare()
    elif sys.argv[1:] == ['launch']:
        launch()
    else:
        raise ValueError('Select prepare or launch')
