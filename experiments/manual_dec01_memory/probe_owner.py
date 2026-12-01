"""Freeze a finite saved-input comparison then run two separate CPU3 processes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from experiments.manual_dec01_memory import cohort, saved_solver as probe
from experiments.manual_dec01_remaining import common08_oom_archive as previous
from experiments.manual_dec01_remaining.afternoon_peer import read, sha
from experiments.manual_dec01_remaining.recover_publication import publish_fresh
from experiments.manual_four_lane.launch_initializer_qualification import identity,stop
from experiments.manual_four_lane.publish_initializer_inputs import enc,save
from experiments.v2302_integrated_psf_capability.assembly import namespace
from experiments.v2334_four_lane_io.entry_support import Group

REPO,ROOT = probe.REPO,probe.ROOT
UNIT='phase-priest-dec01-saved-rss.service'


def prepare():
    Group().close()
    ROOT.mkdir()
    cohort.REGISTRY.parent.mkdir()
    save(cohort.REGISTRY,enc(cohort.build()))
    prior=previous.ROOT
    index=prior/'FROZEN_SOURCE_INPUTS.json.gz'
    names=[*Path(__file__).resolve().parent.glob('*.py'),cohort.REGISTRY,index,
           prior/'ACTUAL_INPUT_RECOVERY.json',prior/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json',
           prior/'COMMON08_OOM_PREFIX.json',previous.ASSIGNMENT/'actual/BATCH_RECORDS.bin',
           Path(previous.__file__)]
    files={str(path.relative_to(REPO)):sha(path) for path in names}
    spec=ROOT/'PROBE_SOURCE.json'
    save(spec,enc(dict(files=files,parent_snapshot_sha256=sha(index),parent_release=464720224,
                       sample_release=464828284,counts=probe.MODE_COUNTS,physical_steps=0,
                       rss_growth_after_first_kib_max=262144,cgroup_max_bytes=4*1024**3,
                       worker='CPU3',total_timeout_s=2400,no_old_once_reopened=True)))
    selected=[str(path.relative_to(REPO)) for path in [*Path(__file__).resolve().parent.glob('*.py'),cohort.REGISTRY,spec]]
    sync=ROOT.with_name(ROOT.name+'_source_sync')
    proof=publish_fresh(root=sync,tag='phase-dec01-saved-priest-memory-source-20261201',
             source_snapshot=index,code=selected,members=sorted(set(selected)|set(files)),
             summary=dict(commit_message='Freeze PRIEST saved-output memory comparison and matched registry',
                          release_name='PRIEST memory comparison source and common-input registry',
                          release_body='Real saved requests. Frozen controlled comparison. No vehicle task results.',
                          snapshot_sha256=sha(spec)))
    save(ROOT/'SOURCE_REMOTE_CLOSURE.json',enc(proof))


def run():
    assert os.sched_getaffinity(0)=={5}
    cg=Path('/sys/fs/cgroup')/Path('/proc/self/cgroup').read_text().strip().split('::')[1].lstrip('/')
    assert cg.name==UNIT
    limits=dict(memory_max=int((cg/'memory.max').read_text()),memory_swap_max=int((cg/'memory.swap.max').read_text()))
    assert limits==dict(memory_max=4*1024**3,memory_swap_max=0)
    proof=read(ROOT/'SOURCE_REMOTE_CLOSURE.json')
    assert proof['all_actual_Git_block_member_whole_index_SHA'] and proof['snapshot_sha256']==sha(ROOT/'PROBE_SOURCE.json')
    deadline=time.time()+2400
    for mode in probe.MODE_COUNTS:
        own=ROOT/mode
        own.mkdir()
        out=own/'actual'
        out.mkdir()
        group=Group()
        child=None
        try:
            save(own/'CGROUP.json',enc(limits))
            save(own/'ONCE.json',enc(dict(identity(os.getpid()),attempts=1,mode=mode,deadline_unix=deadline,
                                         source_sha256=proof['snapshot_sha256'])))
            endpoint=group.endpoint('PRIEST')
            command=['taskset','-c','3','nice','-n','19',*namespace(REPO,Path(probe.__file__),out),mode]
            env=dict(os.environ,JAX_ENABLE_X64='1',JAX_PLATFORMS='cpu',JAX_ENABLE_COMPILATION_CACHE='false',
                     PHASE_FILTER_METHOD='PRIEST',PHASE_UNIFIED_PSF_ROOT='batch-remaining-priest-steering-transition')
            with (own/'CONSOLE.bin').open('xb') as log:
                child=subprocess.Popen(command,env=env,cwd=REPO,stdin=endpoint,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
                save(own/'OWNED_CHILD.json',enc(identity(child.pid)))
                group.attach('PRIEST',child)
                code=child.wait(timeout=max(1,deadline-time.time()))
            path=out/'RESULT.json'
            passed=code==0 and path.is_file() and read(path)['passed']
            save(own/'COMPLETION.json',enc(dict(closed=True,passed=passed,returncode=code,result_sha256=sha(path) if path.is_file() else None)))
            if not passed:
                raise RuntimeError(f'{mode} saved-output measurement failed')
        finally:
            if child is not None: stop(child)
            for a,b in group.pending.values():
                a.close()
                b.close()
            group.pending.clear()
            group.close()


if __name__=='__main__':
    if sys.argv[1:] == ['prepare']: prepare()
    elif sys.argv[1:] == ['run']: run()
    else: raise ValueError('Select prepare or run')
