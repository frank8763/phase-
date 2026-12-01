"""Run the full registered prediction record load on an actual same-source origin."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time


REPO=Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0,str(REPO))

from experiments.manual_dec01_remaining.afternoon_peer import read, saved_frame, sha, sources
from experiments.manual_four_lane.launch_initializer_qualification import identity, save, stop
from experiments.manual_four_lane_batch.production_capacity import remaining_bound
from experiments.v2302_integrated_psf_capability.assembly import namespace
from experiments.v2334_four_lane_io.entry_support import Group, LANES


def worker(root, method, output):
    from experiments.manual_native_prediction_verification import verify

    def actual_origin(which):
        if which!=method:
            raise ValueError('AFTERNOON_CAPACITY_METHOD_ORIGIN')
        receipt=saved_frame(root,method,'cycle_000000_origin.json')['receipt']
        peer=read(root/'online_qualification'/method/'actual/RESULT.json')
        if method in ('PSF','PCBF'):
            from experiments.manual_dec01_memory.night import filter_command
            command=filter_command(peer)
        else:
            proposal=peer['proposal']
            command=proposal['request'] if method=='SCCR' else proposal['raw_request']
        packet=receipt['packet']
        if packet['native_tick']!=0 or packet['dynamic_discovered'] is not False:
            raise ValueError('AFTERNOON_CAPACITY_ORIGIN_CLOCK')
        origin=dict(origin_packet=packet,causal_source=None)
        return root/'qualification'/method/'actual',[(command,origin,origin)]

    verify.fixture=actual_origin
    result=verify.run(method,output)
    print(json.dumps(result,sort_keys=True),flush=True)


def run(root, method):
    from experiments.manual_four_lane.publish_initializer_inputs import save as save_bytes

    if os.sched_getaffinity(0)!={5}:
        raise ValueError('AFTERNOON_CAPACITY_OWNER_CPU5')
    core,_=sources(root,method)
    peer=root/'online_qualification'/method
    proposal=read(peer/'actual/RESULT.json')
    peer_close=read(peer/'COMPLETION.json')
    if (proposal['passed'] is not True or proposal['snapshot_sha256']!=core['snapshot_sha256']
            or peer_close['result_sha256']!=sha(peer/'actual/RESULT.json')):
        raise ValueError('AFTERNOON_CAPACITY_REQUIRES_ACTUAL_SAME_SOURCE_PROPOSAL')
    out=root/'capacity_qualification'/method
    group=Group()
    child=None
    try:
        out.mkdir(parents=True,exist_ok=False)
        actual=out/'actual';actual.mkdir()
        save(out/'ONCE.json',dict(identity(os.getpid()),attempts=1,method=method,
                 snapshot_sha256=core['snapshot_sha256'],maximum_queries=11520,physical_steps_allowed=0))
        endpoint=group.endpoint(method)
        command=['taskset','-c',str(LANES[method]),'nice','-n','19',
                 *namespace(REPO,Path(__file__).resolve(),actual),'worker',str(root),method,str(actual)]
        env=dict(os.environ,PHASE_PREDICTION_SOURCE=root.name,PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',
                 OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
        child=subprocess.Popen(command,cwd=REPO,env=env,stdin=endpoint,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                               start_new_session=True)
        save(out/'OWNED_CHILD.json',identity(child.pid))
        group.attach(method,child)
        stdout,stderr=child.communicate(timeout=min(1810,read(root/'AUTHORIZATION.json')['latest_close_unix']-time.time()))
        save_bytes(out/'STDOUT.bin',stdout)
        save_bytes(out/'STDERR.bin',stderr)
        if child.returncode:
            save(out/'COMPLETION.json',dict(closed=True,passed=False,method=method,returncode=child.returncode))
            raise ValueError('AFTERNOON_CAPACITY_LOAD_FAILED')
        result=json.loads(stdout)
        reservation=remaining_bound(method)
        complete=(result['queries']==11520 and result['original_frame_count']==23053
                  and result['work_and_file_reconciled'] is True
                  and result['source_sha256']==core['scientific_source_sha256']
                  and result['prediction_bytes']<=reservation['items']['prediction_bytes'])
        if not complete:
            raise ValueError('AFTERNOON_CAPACITY_ACTUAL_LOAD_INCOMPLETE')
        result.update(passed=True,snapshot_sha256=core['snapshot_sha256'],record_reservation=reservation)
        save(actual/'RESULT.json',result)
        save(out/'COMPLETION.json',dict(closed=True,passed=True,method=method,result_sha256=sha(actual/'RESULT.json')))
        return result
    finally:
        if child is not None:
            stop(child)
        for a,b in group.pending.values():
            a.close();b.close()
        group.pending.clear()
        group.close()


if __name__=='__main__':
    operation, path, method,*rest=sys.argv[1:]
    if operation=='worker':
        worker(Path(path),method,Path(rest[0]))
    else:
        print(json.dumps(run(Path(path).absolute(),method),sort_keys=True))
