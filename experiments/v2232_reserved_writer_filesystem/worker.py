"""Actual file encoder/fsync/bit readback; historical frame replicas, no plant."""
import datetime,hashlib,importlib.util,json,os,signal,sys,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sys.path.insert(0,str(R))
from cumulative_sink import CumulativeFailureSink
from quota_binding import create,allocated,ledger,CAP
from experiments.v2231_all_exception_capture.reserved_sink import KEY,TOTAL
OUT=S/'RESERVED_WRITER_FILESYSTEM_IO.json';FIX=S/'V2232_RESERVED_WRITER_FIXTURE'

def manifest():
    rows=[]
    if FIX.exists():
        for p in sorted(FIX.rglob('*')):
            assert not p.is_symlink()
            if p.is_file():
                st=p.stat();rows.append(dict(path=str(p.relative_to(R)),bytes=st.st_size,allocated=st.st_blocks*512,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino))
    return rows

def execute():
    assert os.sched_getaffinity(0)=={5}and not FIX.exists()and not OUT.exists()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('FILESYSTEM_IO120S')));signal.alarm(120)
    pre=json.loads((S/'RESERVED_WRITER_FILESYSTEM_PRECHARGE.json').read_bytes())
    import numpy as np
    FIX.mkdir();profiles=[]
    path=R/'experiments/v1436_pathlib_control_rename/bounded_io.py'
    spec=importlib.util.spec_from_file_location('V2232_original_write_boundary',path)
    boundary=importlib.util.module_from_spec(spec);spec.loader.exec_module(boundary)
    for number,(name,h)in enumerate(pre['inputs'].items()):
        original=R/name;assert hashlib.sha256(original.read_bytes()).hexdigest()==h
        with np.load(original,allow_pickle=False)as saved:
            state={key:saved[key].copy()for key in saved.files}
        assert set(state)=={'qpos','qvel','ctrl','mocap_pos','mocap_quat','time'}
        injected=[]
        if number==1:
            assert state['qvel'].size>=2
            state['qvel'].view(np.uint64).flat[:2]=[0x7ff8000000001234,0x8000000000000000]
            injected=['qvel[0]=quietNaN_payload_0x1234','qvel[1]=negative_zero']
        output=FIX/('independent_profile_'+str(number));output.mkdir()
        quota,census,quota_source,base=create(output)
        sink=CumulativeFailureSink(quota,output=output,np=np,expected_shapes={k:v.shape for k,v in state.items()})
        held_proof=dict(quota.last);assert held_proof['unwritten_holds_bytes']==TOTAL
        # Explicit expired-grant fault injection; NOT prepare_grant, which
        # remains restricted to CPU2/original runtime and is never called.
        expired=dict(owner_pid=os.getpid(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),expires_monotonic=time.monotonic()-1)
        quota.grant=dict(expired)
        record=dict(fixture_only=True,independent_historical_frame_replica=True,original_input=name,original_input_sha256=h,not_temporal_trajectory=True,injected_float_bits=injected,native_status='RETURNED',status_is_saved_record_label_NOT_new_native_return=True,before_state={k:v.copy()for k,v in state.items()},immediate_native_state={k:v.copy()for k,v in state.items()},after_state={k:v.copy()for k,v in state.items()},contacts_appended=[],contact_classification_available=False,original_contact_history_not_in_failed_NPZ=True)
        with boundary.OutputBoundary(output,sink.charge):
            refused=False
            try:(output/'NORMAL_WRITE_MUST_NOT_EXIST').write_bytes(b'no')
            except AssertionError as error:assert 'BYTE_GRANT_EXPIRED'in str(error);refused=True
            assert refused and not(output/'NORMAL_WRITE_MUST_NOT_EXIST').exists()
            receipt=sink(record)
        assert quota.grant==expired and receipt['complete_original_failure_capture']
        assert 0<sink.remaining<TOTAL and quota.holds[KEY]==sink.remaining
        assert all(v<=256*1024 for v in sink.debited.values())
        profiles.append(dict(original_input=name,original_input_sha256=h,fixture_is_three_replicas_of_one_saved_frame_not_trajectory=True,injected_bits=injected,actual_quota_hold_proof=held_proof,actual_allocation_census=census,manual_expired_grant_injection_NOT_prepared_native_grant=True,normal_write_refused_before_open=True,NPZ_encoder_flush_file_directory_fsync_and_all_bits_readback_returned=True,receipt=receipt,cumulative_emitted_bytes=sum(sink.emitted.values()),reserved_debit=TOTAL-sink.remaining,write_interceptions=sink.write_checks,quota_source_SHA256=hashlib.sha256(quota_source.read_bytes()).hexdigest(),base_quota_source_SHA256=hashlib.sha256(Path(base.__file__).read_bytes()).hexdigest()))
        # End this IO profile permanently before the next independent hold.
        sink.poisoned=True;quota.grant=None;quota.release(KEY)
        assert not quota.holds
    assert allocated(FIX)<=pre['maximum_fixture_allocated']
    return dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),scope='REAL_FILESYSTEM_ORIGINAL_NPZ_SCHEMA_RESERVED_WRITER_IO_NOT_PHYSICAL_OR_FUTURE_CAPACITY_QUALIFICATION',filesystem_IO_checks_passed=True,profiles=profiles,fixture_allocated=allocated(FIX),fixture_cleanup_manifest=manifest(),numpy_version=np.__version__,numpy_internal_native_work_unknown=True,original_input_bytes_unchanged=True,actual_unchanged_quota_hold_engine_with_new_conservative_actual_census=True,original_baseline_unchanged=14873092096,global_cap_unchanged=16106127360,V2226_unique_credit_not_recounted=True,capacity_ledger_sha256=hashlib.sha256(CAP.read_bytes()).hexdigest(),original_grant_prepare_never_called=True,contact_history_missing_preserved_as_missing=True,nonfinite_fullstate_bits_tested_not_nonfinite_contact_metadata=True,live_driver_future_contact_capacity_Source_dependencies_replay_auditor_qualified=False,original_model_factory_vehicle_Controller_NN_renderer_physics_replay_scientific_audit_Source_calls=0,common120_mechanism20_new8_unchanged=True,physical_authorized=False,source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in [C/'cumulative_sink.py',C/'quota_binding.py',Path(__file__),C/'PROTOCOL.md',R/'experiments/v2231_all_exception_capture/reserved_sink.py',path]})

if __name__=='__main__':
    try:result=execute()
    except BaseException as error:result=dict(filesystem_IO_checks_passed=False,first_error=repr(error),no_blind_retry=True,fixture_cleanup_manifest=manifest(),physical_authorized=False,original_model_physics_Source_replay_audit_calls=0)
    raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n';assert len(raw)<=16384
    with OUT.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:result[k]for k in ['filesystem_IO_checks_passed','first_error','fixture_allocated']if k in result}))
