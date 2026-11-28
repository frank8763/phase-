"""Actual OS namespace/socket tests, separate from original solver/session tests."""
import hashlib,json,os,signal,time,traceback
from pathlib import Path
from namespace import command,R
from parent import ParentTransport
C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';FIX=S/'V2241_IO_FIXTURE';OUT=S/'PARENT_READONLY_TRANSPORT.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def manifest():
    rows=[]
    if FIX.exists():
        for p in FIX.iterdir():
            assert p.is_file()and not p.is_symlink();st=p.stat()
            rows.append(dict(path=str(p.relative_to(R)),bytes=st.st_size,allocated=st.st_blocks*512,sha256=sha(p),mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,nlink=st.st_nlink))
    return rows
def main():
    assert os.sched_getaffinity(0)=={5}and os.getpriority(os.PRIO_PROCESS,0)==19
    assert not FIX.exists()and not OUT.exists();signal.alarm(120)
    FIX.mkdir();sentinel=FIX/'SENTINEL.txt';sentinel.write_bytes(b'V2241 own IO fixture; never an original input\n');original=sha(sentinel)
    rows=[];first_error=None;chunks=[]
    try:
        cmd=['taskset','-c','5','nice','-n','19',*command(C/'probe.py')]
        assert '--bind'not in cmd and '--unshare-all'in cmd
        for bad in (False,True):
            own=[];peer=None
            try:
                peer=ParentTransport(cmd,maximum_frames=2,console_cap=32768,save_chunk=own.append,deadline=time.monotonic()+20.)
                one=dict(probe_profile='wrong_ack'if bad else'valid',sequence=0,deliberately_wrong_ack=bad)
                if bad:
                    try:peer.query(one,seconds=10.)
                    except AssertionError as error:assert 'FILTER_CURRENT_TRANSPORT_ACK'in str(error)
                    else:raise AssertionError('WRONG_ACK_ACCEPTED')
                    assert peer.poisoned and peer.replies==0 and peer.channel.pending is not None
                    try:peer.query(dict(sequence=1),seconds=1.)
                    except AssertionError:pass
                    else:raise AssertionError('RETRY_AFTER_WRONG_ACK')
                else:
                    for i in range(2):
                        reply=peer.query(dict(one,sequence=i),seconds=10.);facts=reply['probe']
                        assert facts['affinity']==[5]and facts['nice']==19 and not facts['numerical_or_model_modules_loaded']
                        assert facts['sentinel_SHA256']==original and facts['tmpfs_write_succeeded']and facts['persistent_write_denied_errno']in(13,30)
                peer.close();summary=peer.summary()
                assert summary['child_returncode']==0 and summary['closed']
                assert summary['poisoned']is bad and summary['acknowledged_frames']==(0 if bad else 2)
                assert not Path('/proc',str(summary['owned_child']['pid'])).exists()
                assert sha(sentinel)==original
                console=b''.join(bytes.fromhex(v['hex'])for v in own)
                assert len(console)==summary['console_bytes']and hashlib.sha256(console).hexdigest()==summary['console_SHA256']
                rows.append(dict(profile='wrong_ack'if bad else'valid',actual_kernel_namespace_IO=True,summary=summary,raw_console_chunks=own,command_SHA256=hashlib.sha256(json.dumps(cmd).encode()).hexdigest(),actual_non_numerical_probe_only=True))
            finally:
                if peer is not None:peer.close()
                chunks.extend(own)
    except BaseException as error:first_error=dict(error=repr(error),traceback=traceback.format_exc())
    passed=first_error is None and len(rows)==2
    inputs=['tools/isolate.py','experiments/v2151_psf_wrapper_identity_binding/channel.py','experiments/v2151_psf_wrapper_identity_binding/native_client.py','experiments/v2141_pcbf_progress_scope/native_client.py']
    result=dict(checks_passed=passed,scope='ACTUAL_PARENT_SOCKET_AND_READONLY_PHASE_NAMESPACE_IO_NOT_FILTER_OR_PHYSICAL_QUALIFICATION',first_error=first_error,profiles=rows,partial_raw_chunks_if_failure=chunks if not passed else[],
        fixture_manifest=manifest(),fixture_directory_identity=dict(device=FIX.stat().st_dev,inode=FIX.stat().st_ino),
        correct_resource_dimensions=dict(PSF_worker_RLIMIT_FSIZE=1048576,PSF_parent_console_bytes=33554432,PCBF_worker_RLIMIT_FSIZE=4194304,PCBF_parent_console_bytes=4194304),
        probe_console_limit=32768,production_console_volumes_not_exercised=True,
        original_V2240_checker_session_or_real_worker_executed=False,
        real_core_solver_nominal_geometry_numpy_scipy_Source_factory_models_render_policy_physics_replay_scientific_audit_calls=0,
        no_CPU6_or_CPU2_work=True,physical_authorized=False,formal_remaining=48,new_global_credit=0,
        source_SHA256={str(p.relative_to(R)):sha(p)for p in C.iterdir()if p.suffix in('.py','.md')},input_SHA256={n:sha(R/n)for n in inputs},created_unix=time.time())
    raw=json.dumps(result,separators=(',',':')).encode()+b'\n';assert len(raw)<=24576
    with OUT.open('xb')as f:f.write(raw)
    print(json.dumps(dict(checks_passed=passed,profiles=len(rows),first_error=first_error,output_bytes=len(raw))))
    if not passed:raise SystemExit(1)
if __name__=='__main__':main()
