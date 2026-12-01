"""Exercise one same-source production proposal after a complete stop qualification."""

from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time


REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def sources(root, method):
    from experiments.manual_four_lane.source_snapshot import load_snapshot

    auth=read(root/'AUTHORIZATION.json')
    core=read(root/'SOURCE_FREEZE.json')
    recovery=read(root/'ACTUAL_INPUT_RECOVERY.json')
    closed=read(root/'RESULT_REMOTE_CLOSURE.json')
    fixed=read(root/'ROUND_RESULT.json')
    index=root/'FROZEN_SOURCE_INPUTS.json.gz'
    if (auth['methods']!=[method] or fixed['passed'] is not True
            or core['snapshot_sha256']!=sha(index) or recovery['snapshot_sha256']!=sha(index)
            or closed['snapshot_sha256']!=sha(index) or fixed['snapshot_sha256']!=sha(index)
            or not recovery['all_actual_Git_block_member_whole_index_SHA']
            or not closed['all_actual_Git_block_member_whole_index_SHA']
            or time.time()>=auth['new_vehicle_cutoff_unix'] or time.time()+610>auth['latest_close_unix']):
        raise ValueError('AFTERNOON_PEER_REQUIRES_REAL_SAME_SOURCE_FIXED_STOP_AND_CLOCK')
    return core, load_snapshot(index)['files']


def saved_frame(root, method, name):
    import numpy as np
    from experiments.manual_four_lane_batch.batch_records import Reader
    from experiments.manual_four_lane_batch.compact_paths import CompactPaths

    out=root/'qualification'/method/'actual'
    result=read(out/'RESULT.json')
    if sha(out/'RESULT.json')!=read(root/'ROUND_RESULT.json')['actual_result_sha256']:
        raise ValueError('AFTERNOON_FIXED_STOP_RESULT_CHANGED')
    path=out/'BATCH_RECORDS.bin'
    receipt=result['batch_records']
    if path.stat().st_size!=receipt['bytes'] or sha(path)!=receipt['file_sha256']:
        raise ValueError('AFTERNOON_PEER_REQUIRES_SEALED_FIXED_STOP_FRAME')
    with path.open('rb') as stream:
        reader=Reader(stream,byte_cap=receipt['bytes'])
        if reader.chain.hex()!=receipt['chain_sha256']:
            raise ValueError('AFTERNOON_PEER_FRAME_CHAIN')
        records=CompactPaths(out,reader,numpy=np,fallback_json=read,fallback_npz=np.load,fallback_sha=sha)
        return records.read_json(out/name)


def sccr_proposal(root):
    from experiments.v1288_baseline_interface.contract import twist
    from experiments.v2175_sccr_persistent_controller.controller import Controller

    if os.sched_getaffinity(0)!={2}:
        raise ValueError('SCCR_ACTUAL_FRAME_CPU2_ONLY')
    _,files=sources(root,'SCCR')
    controller_path='experiments/v2175_sccr_persistent_controller/controller.py'
    if sha(REPO/controller_path)!=files[controller_path]:
        raise ValueError('SCCR_SAME_SOURCE_CONTROLLER_BYTES')
    frame=saved_frame(root,'SCCR','SCCR_UNION_000000.json')
    episode=read(root/'qualification/SCCR/PILOT_TASK.json')['run_id']
    controller=Controller(episode)
    try:
        result=controller.propose(frame,episode_id=episode)
        twist(*result['request'][:2])
        assert result['physical_authority'] is False and result['origin_native']==0 and controller.commits==0
    finally:
        controller.close()
    return dict(proposal=result,new_vehicle_native=0,source_record_digest=frame['sensor_packet_sha256'])


def request_stream():
    # receive() sets a deadline on a duplicate of stdin. O_NONBLOCK is
    # shared by both descriptors and would make readline mistake a gap for EOF.
    os.set_blocking(sys.stdin.fileno(), True)
    return sys.stdin.buffer


def worker(root, *, retained=False):
    sys.path[:0]=[str(REPO/'experiments/manual_four_lane'),str(REPO/'experiments/v2271_joined_initializer_recording_driver')]
    import context
    from experiments.manual_dec01_remaining.priest_worker import serve
    from experiments.manual_four_lane.native_affinity import install as seal
    from experiments.v2333_manual_four_cpu.resource_policy import install
    from experiments.v2334_four_lane_io.entry_support import receive,verify

    install('PRIEST')
    seal()
    locks,identity=receive('PRIEST')
    try:
        request_stream()
        core,files=sources(root,'PRIEST')
        scope=root/('retained_online/PRIEST' if retained else 'online_qualification/PRIEST')
        grant=read(scope/'WINDOW.json')
        claim=read(scope/'ONCE.json')
        if (claim['snapshot_sha256']!=core['snapshot_sha256'] or claim['attempts']!=1
                or claim['boot_id']!=identity['boot_id'] or grant['boot_id']!=identity['boot_id']):
            raise ValueError('AFTERNOON_PEER_ONCE_OR_BOOT')
        verify(locks)
        for name,expected in files.items():
            if sha(REPO/name)!=expected:
                raise ValueError('AFTERNOON_PEER_SOURCE_CHANGED:'+name)
        serve(context,files,grant)
    finally:
        for fd in locks:
            os.close(fd)


def exchange(group, child, outgoing, raw, actual):
    from experiments.manual_four_lane.launch_initializer_qualification import stop
    from experiments.manual_four_lane.publish_initializer_inputs import save as save_bytes

    failure=None
    try:
        group.attach('PRIEST',child)
        outgoing.settimeout(30)
        for offset in range(0,len(raw),4096):
            outgoing.sendall(raw[offset:offset+4096])
        outgoing.shutdown(socket.SHUT_WR)
    except (OSError, ValueError) as error:
        failure=error
    finally:
        outgoing.close()
    try:
        stdout,stderr=child.communicate(timeout=5 if failure else 605)
    except subprocess.TimeoutExpired as error:
        if failure is None:
            failure=error
        stop(child)
        stdout,stderr=child.communicate(timeout=5)
    for name,body in [('STDOUT.bin',stdout),('STDERR.bin',stderr)]:
        if len(body)>2*1024**2:
            raise ValueError('AFTERNOON_PEER_TRANSCRIPT_LIMIT') from failure
        save_bytes(actual/name,body)
    if failure is not None:
        raise failure
    return stdout


def owner(root, method, *, retained=False):
    from experiments.manual_four_lane.launch_initializer_qualification import identity, save, stop
    from experiments.manual_four_lane.publish_initializer_inputs import save as save_bytes
    from experiments.v2334_four_lane_io.entry_support import Group
    from experiments.v2302_integrated_psf_capability.assembly import namespace

    if os.sched_getaffinity(0)!={5}:
        raise ValueError('AFTERNOON_PEER_OWNER_CPU5')
    core,source=sources(root,method)
    out=root/('retained_online' if retained else 'online_qualification')/method
    if out.exists():
        raise ValueError('AFTERNOON_PEER_ONCE_ALREADY_USED')
    group=Group()
    child=None
    try:
        if method=='SCCR':
            out.mkdir(parents=True,exist_ok=False)
            actual=out/'actual';actual.mkdir()
            save(out/'ONCE.json',dict(identity(os.getpid()),method=method,attempts=1,snapshot_sha256=core['snapshot_sha256']))
            program='from pathlib import Path; import sys,json; from experiments.manual_dec01_remaining.afternoon_peer import sccr_proposal; print(json.dumps(sccr_proposal(Path(sys.argv[1]))))'
            python=Path.home()/'miniconda3/envs/mk_mujoco/bin/python'
            env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
                     MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
            raw=subprocess.check_output(['taskset','-c','2','nice','-n','19',str(python),'-B','-c',program,str(root)],
                                        cwd=REPO,env=env,timeout=40)
            report=json.loads(raw)
            report.update(passed=True,exact_production_controller=True,method=method,snapshot_sha256=core['snapshot_sha256'],
                          scientific_source_sha256=core['scientific_source_sha256'])
            save(actual/'RESULT.json',report)
            save(out/'COMPLETION.json',dict(passed=True,closed=True,method=method,result_sha256=sha(actual/'RESULT.json')))
            return report

        import numpy as np
        from experiments.manual_dec01_remaining.priest_formal_audit import verify_reply
        from experiments.manual_dec01_remaining.priest_online import frame_ack, request
        from experiments.manual_dec01_remaining.priest_transport import SCOPE, selected_port

        if retained:
            from experiments.manual_four_lane.priest_projection import SIGNED_ORIGIN_AUTHORIZATION
            record=root/'RETAINED_ORIGIN_WIRE.json'
            grant=read(root/'AUTHORIZATION.json')
            if (SIGNED_ORIGIN_AUTHORIZATION not in source
                    or grant.get('retained_native_15_max_queries')!=1
                    or sha(record)!=source[str(record.relative_to(REPO))]):
                raise ValueError('PRIEST_ACTUAL_RETAINED_ORIGIN_AUTHORITY')
            frame=read(record)
            if frame['bundle']['current']['signed_initial_speed_m_s']>=0. or frame['frame']['current']['native']!=15:
                raise ValueError('PRIEST_ACTUAL_RETAINED_NEGATIVE_SPEED_REQUIRED')
        else:
            frame=saved_frame(root,'PRIEST','FILTER_QUERY_0000_INPUT.json')
        if frame != request(frame['frame'],frame['selected'],selected_port(source),source,sequence=0):
            raise ValueError('AFTERNOON_PEER_FIXED_STOP_SHARED_REQUEST_CHANGED')
        ack=frame_ack(frame)
        raw=json.dumps(frame,allow_nan=False).encode()+b'\n'
        out.mkdir(parents=True,exist_ok=False)
        actual=out/'actual';actual.mkdir()
        started=identity(os.getpid())
        save(out/'WINDOW.json',dict(scope=SCOPE,models_authorized=False,run_id=frame['frame']['current']['run_id'],
                    first_input_sha256=frame['frame']['current']['input_sha256'],absolute_deadline_unix=time.time()+600,
                    hard_stop_monotonic=time.monotonic()+600,boot_id=started['boot_id']))
        save(out/'ONCE.json',dict(started,method=method,attempts=1,snapshot_sha256=core['snapshot_sha256']))
        save_bytes(actual/'WIRE.json',raw)
        endpoint=group.endpoint('PRIEST')
        outgoing=group.pending['PRIEST'][0].dup()
        command=['taskset','-c','3','nice','-n','19',*namespace(REPO,Path(__file__).resolve(),actual),'worker',str(root)]
        if retained:
            command.append('retained')
        from experiments.manual_four_lane_batch.production_capacity import REMAINING_SOURCES
        selection=next(key for key,name in REMAINING_SOURCES.items() if name==root.name)
        env=dict(os.environ,PHASE_FILTER_METHOD='PRIEST',PHASE_UNIFIED_PSF_ROOT='batch-'+selection,
                 JAX_ENABLE_X64='1',JAX_PLATFORMS='cpu',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',
                 OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
        child=subprocess.Popen(command,cwd=REPO,env=env,stdin=endpoint,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                               start_new_session=True)
        with outgoing:
            save(out/'OWNED_CHILD.json',identity(child.pid))
            stdout=exchange(group,child,outgoing,raw,actual)
        replies=[json.loads(line[13:]) for line in stdout.splitlines() if line.startswith(b'FILTER_REPLY ')]
        closes=[json.loads(line[14:]) for line in stdout.splitlines() if line.startswith(b'FILTER_CLOSED ')]
        if child.returncode!=0 or len(replies)!=1 or len(closes)!=1 or replies[0]['transport_ack']!=ack:
            raise ValueError('AFTERNOON_REAL_PEER_RETURN_AND_CLOSE_REQUIRED')
        proposal=verify_reply(np,frame,replies[0],source=source)
        if (proposal is None or closes[0]['optimizer_calls']!=1 or closes[0]['models']!=0
                or closes[0]['NLP_returns']!=replies[0]['answer']['evidence']['PROJECTION_RAW_RETURN.json']['calls']):
            raise ValueError('AFTERNOON_PEER_COMMAND_OR_WORK_MISSING')
        report=dict(passed=True,method=method,snapshot_sha256=core['snapshot_sha256'],
          scientific_source_sha256=core['scientific_source_sha256'],new_vehicle_native=0,
          proposal=proposal,reply=replies[0],worker_close=closes[0],independent_projection_readback=True,
          retained_origin_native=frame['frame']['current']['native'] if retained else None)
        save(actual/'RESULT.json',report)
        save(out/'COMPLETION.json',dict(passed=True,closed=True,method=method,result_sha256=sha(actual/'RESULT.json')))
        return report
    except BaseException as error:
        if child is not None:
            stop(child)
        if (out/'ONCE.json').exists() and not (out/'COMPLETION.json').exists():
            save(out/'COMPLETION.json',dict(passed=False,closed=True,method=method,error=repr(error),
                                          returncode=child.returncode if child is not None else None))
        raise
    finally:
        if child is not None:
            stop(child)
        for a,b in group.pending.values():
            a.close();b.close()
        group.pending.clear()
        group.close()


if __name__=='__main__':
    if sys.argv[1]=='worker':
        worker(Path(sys.argv[2]),retained=len(sys.argv)>3 and sys.argv[3]=='retained')
    else:
        print(json.dumps(owner(Path(sys.argv[2]).absolute(),sys.argv[3],retained=sys.argv[1]=='retained'),sort_keys=True))
