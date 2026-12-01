"""Compare actual CEM coefficients, projected vector and actuator request with common_08."""

from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import resource
import sys
import time
from types import ModuleType, SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO))
from experiments.manual_dec01_memory.solver_identity import AuthorKernel
from experiments.manual_dec01_remaining import common08_oom_archive as previous
from experiments.manual_dec01_remaining.afternoon_peer import read, sha
from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.v2334_four_lane_io.entry_support import receive, verify

ROOT = REPO/'runs/manual_dec01_memory_comparison'
MODE_COUNTS = {'original':6, 'repair':234}


def inputs():
    out = previous.ASSIGNMENT/'actual'
    path = out/'BATCH_RECORDS.bin'
    body = path.read_bytes()
    report = read(previous.ROOT/'COMMON08_OOM_PREFIX.json')
    if sha256(body).hexdigest()!=report['batch_records']['sha256']:
        raise ValueError('Saved formal record SHA differs')
    reader = previous.UnsealedPrefix(BytesIO(body),len(body))
    if reader.chain.hex()!=report['batch_records']['prefix_chain_sha256']:
        raise ValueError('Saved formal prefix chain differs')
    return out, previous.CompactPaths(out,reader,numpy=None,fallback_npz=None,fallback_json=None,fallback_sha=None)


def rss_kib():
    return int(next(line for line in Path('/proc/self/status').read_text().splitlines()
                    if line.startswith('VmRSS:')).split()[1])


def worker(mode):
    from experiments.v2333_manual_four_cpu.resource_policy import install,report
    from experiments.manual_four_lane.native_affinity import install as seal
    install('PRIEST')
    seal()
    locks, identity = receive('PRIEST')
    own = ROOT/mode
    result = dict(mode=mode,passed=False,closed=False,actual_cpu=identity['actual_cpu'],samples=[],
                  vehicle_steps=0,physical_replay=0,formal_starts=0)
    try:
        files = load_snapshot(previous.ROOT/'FROZEN_SOURCE_INPUTS.json.gz')['files']
        grant = read(own/'ONCE.json')
        remote = read(ROOT/'SOURCE_REMOTE_CLOSURE.json')
        assert grant['boot_id']==identity['boot_id'] and remote['all_actual_Git_block_member_whole_index_SHA']
        assert grant['source_sha256']==sha(ROOT/'PROBE_SOURCE.json')==remote['snapshot_sha256']
        assert all(sha(REPO/n)==h for n,h in read(ROOT/'PROBE_SOURCE.json')['files'].items())
        assert all(sha(REPO/n)==h for n,h in files.items())
        assert time.time()<grant['deadline_unix']
        # The peer and its descendants must have a kernel-enforced physical memory ceiling.
        host_limit = read(own/'CGROUP.json')
        assert host_limit['memory_max']==4*1024**3 and host_limit['memory_swap_max']==0
        sys.path.insert(0,str(REPO/'experiments/manual_four_lane'))
        from experiments.manual_dec01_remaining import priest_worker, priest_online
        from experiments.manual_dec01_remaining.priest_transport import selected_port,projection_input_receipt
        from experiments.manual_four_lane import priest_author_qualification as original
        from experiments.v1487_priest_optimizer_contract.cpu_source import prepare_cpu_source
        original.check_dependencies()
        sys.path.insert(0,str(original.DEPS/'site'))
        sys.meta_path.insert(0,priest_worker.NoVehicleImports())
        import jax
        import jax.numpy as jnp
        import numpy as np
        from scipy.optimize import minimize
        from experiments.manual_dec01_remaining.priest_formal_audit import verify_reply
        assert jax.config.x64_enabled and [d.platform for d in jax.devices()]==['cpu']
        port=prepare_cpu_source()
        bound=selected_port(files)
        original.load('bernstein_coeff_order10_arbitinterval',original.ARCHIVED/'bernstein_coeff_order10_arbitinterval.py')
        module=ModuleType('manual_priest_formal_author')
        module.__file__=str(original.ARCHIVED/'mpc_non_dy.py')
        sys.modules[module.__name__]=module
        exec(compile(port['source'],module.__file__,'exec',dont_inherit=True),vars(module))
        kernel=SimpleNamespace(module=module,**bound)
        stable=AuthorKernel(kernel,jax.clear_caches)
        author=priest_online.author_runner(original.HERE/'priest_author.py')
        out, records=inputs()
        digest=sha256()
        for i in range(MODE_COUNTS[mode]):
            start=time.monotonic()
            check_deadline=min(grant['deadline_unix'],time.time()+590)
            stem=f'FILTER_QUERY_{i:04d}'
            msg=records.read_json(out/(stem+'_INPUT.json'))
            expected=records.read_json(out/(stem+'_RESULT.json'))
            bundle=msg['bundle']
            req=bundle['author']
            authority=dict(absolute_deadline_unix=check_deadline,hard_stop_monotonic=start+(check_deadline-time.time()),
                           kernel_source_sha256=bound['ported_sha256'])
            def verify_author(value,origin,query):
                verify(locks)
                if (value!=authority or origin!=bundle['current'] or query!=req
                        or time.time()>=check_deadline):
                    raise ValueError('Saved request or deadline differs')
            evidence={}
            def record(name,value):
                if name in evidence: raise ValueError('Duplicate solver evidence')
                evidence[name]=projection_input_receipt(value) if name=='PROJECTION_INPUT.json' else value
            stages=[]
            budget=original.work_budget(authority,stages.append)
            projection=dict(scope=priest_worker.PROJECTION_SCOPE,models_authorized=False,
                            actual_remote_source_verified=True,maximum_projection_calls=1,
                            implementation_sha256=files['experiments/manual_four_lane/priest_projection.py'],
                            input_sha256=priest_online.digest(bundle['projection']),deadline_unix=check_deadline)
            answer=priest_online.solve(msg,expected_sequence=i,source=files,port=bound,
                    kernel=stable.for_request(req) if mode=='repair' else kernel,jnp=jnp,jax=jax,np=np,
                    minimize=minimize,load=original.load,author=author,budget=budget,
                    author_authority=authority,verify_author=verify_author,
                    projection_authority=lambda:projection,record=record)
            verified=dict(passed=True,transport_ack=answer['transport_ack'],
                          answer=dict(reply=answer,evidence=evidence,stages=stages))
            proposed=verify_reply(np,msg,verified,source=files)
            raw=enc([answer,evidence,proposed['raw_request']])
            wanted=enc([expected['answer']['reply'],expected['answer']['evidence'],
                        records.read_json(out/(stem+'_PROPOSAL.json'))['raw_request']])
            if raw!=wanted:
                raise ValueError(f'Saved solver output differs at query {i}')
            digest.update(sha256(raw).digest())
            sample=dict(query=i,rss_kib=rss_kib(),peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                        cem_cache=module.batch_crowd_nav.compute_cem._cache_size(),elapsed_s=time.monotonic()-start)
            result['samples'].append(sample)
            if i<6 or (i+1)%16==0: print(json.dumps(sample),flush=True)
        samples=result['samples']
        increase=max(s['rss_kib'] for s in samples[1:])-samples[0]['rss_kib']
        result.update(verified_queries=len(samples),exact_output_chain=digest.hexdigest(),
                      constructor_calls=stable.constructor_calls if mode=='repair' else len(samples),
                      static_identities=stable.static_identities if mode=='repair' else len(samples),
                      rss_increase_after_first_kib=increase,threads=report()['actual_thread_affinities'])
        if mode=='original':
            result['growth_reproduced']=(samples[-1]['cem_cache']>=len(samples) and increase>128*1024)
            result['passed']=result['growth_reproduced']
        else:
            result['passed']=(max(s['cem_cache'] for s in samples)==1 and increase<256*1024
                and max(s['peak_kib'] for s in samples)<3*1024**2 and stable.static_identities==1
                and stable.constructor_calls==len(samples))
    except BaseException as error:
        import traceback
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        result['closed']=True
        save(own/'actual/RESULT.json',enc(result))
        for fd in locks: os.close(fd)
    return int(not result['passed'])


if __name__=='__main__':
    raise SystemExit(worker(sys.argv[1]))
