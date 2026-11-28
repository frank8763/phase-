"""One actual large filesystem scope with synthetic failure data; no plant."""
import hashlib,importlib.util,json,os,resource,signal,sys,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sys.path.insert(0,str(R));sys.path.insert(0,str(C))
from durable import DurableFailureSink,FIELDS
from experiments.v2247_planned_exception_channel.channel import plan,encoded,KEY
from experiments.v2242_current_census_binding.census import CurrentCensus
FIX=R/'runs/v2248_planned_exception_filesystem'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def manifest():
    rows=[]
    for p in sorted(FIX.rglob('*')):
        assert not p.is_symlink()
        if p.is_file():
            st=p.stat();rows.append(dict(path=str(p.relative_to(R)),bytes=st.st_size,allocated=st.st_blocks*512,sha256=sha(p),mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,nlink=st.st_nlink))
    return rows
def load(path,name):
    sp=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
def execute():
    assert os.sched_getaffinity(0)=={5};signal.alarm(300);resource.setrlimit(resource.RLIMIT_AS,(4*1024**3,4*1024**3))
    assert not any(n in sys.modules for n in ['mujoco','torch','jax','scipy'])
    import numpy as np
    pre=json.loads((S/'PLANNED_EXCEPTION_FILESYSTEM_PRECHARGE.json').read_bytes());name,h=next(iter(pre['input'].items()));original=R/name;assert sha(original)==h
    with np.load(original,allow_pickle=False)as saved:state={k:saved[k].copy()for k in saved.files}
    assert set(state)==FIELDS
    state['qvel'].view(np.uint64).flat[:2]=[0x7ff8000000001234,0x8000000000000000]
    shapes={k:v.shape for k,v in state.items()};source=R/'experiments/v2151_psf_wrapper_identity_binding/granted_quota.py';mod=load(source,'V2248_original_quota')
    census=CurrentCensus(FIX);census.install(mod)
    boundary_path=R/'experiments/v1436_pathlib_control_rename/bounded_io.py';boundary=load(boundary_path,'V2248_original_boundary')
    limits=dict(storage_limit_bytes=16106127360,maximum_task_evidence_bytes=234881024,remaining_archive_download_reserve_bytes=285212672,root_reserve_bytes=536870912)
    profiles=[]
    for number,status in enumerate(['RETURNED','INFLIGHT_UNKNOWN']):
        output=FIX/('returned'if number==0 else'unknown');assert output.is_dir()and not any(output.iterdir())
        quota=mod.EvidenceQuota(FIX,limits);quota.bind_external_names([]);quota.write_enforcement_active=True
        p=plan(53,catalog_upper=1048576,error_text_upper=1048576)if number==0 else plan(2,catalog_upper=8192,error_text_upper=8192)
        sink=DurableFailureSink(quota,output=output,np=np,expected_shapes=shapes,plan=p);hold=dict(quota.last)
        expired=dict(owner_pid=os.getpid(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),expires_monotonic=time.monotonic()-1);quota.grant=dict(expired)
        raw=dict(geom1=51 if number==0 else 0,geom2=52 if number==0 else 1,distance_f64_bits='7ff8000000001234',position_f64_bits=['7ff0000000000000','8000000000000000','0000000000000001'])
        count=p.contact_upper if number==0 else 1
        catalog=dict(geoms=[dict(geom_id=i,category='synthetic_only')for i in range(p.ngeom)])
        errors=[dict(type='SyntheticError',repr='synthetic-record')]
        if number==0:
            catalog['padding']='C'*(1048576-len(encoded(catalog))-128)
            errors=[dict(type='SyntheticError',repr='E'*65000)for _ in range(16)]
        assert len(encoded(catalog))<=p.catalog_upper and len(encoded(errors))<=p.error_text_upper
        record=dict(fixture_only=True,not_physical_contacts_or_return=True,native_status=status,sticky_native_block_after_step_exception=True,
            before_state={k:v.copy()for k,v in state.items()},after_state={k:v.copy()for k,v in state.items()},
            raw_contact_before=dict(captured=True,ncon=count,contacts=[raw]*count),raw_contact_final=dict(captured=True,ncon=count,contacts=[raw]*count),
            catalog_snapshot=catalog,original_exception_chain=errors,contacts_appended=[[(raw['geom1'],raw['geom2'],'robot_obstacle_penetration',float('-inf'))]*count])
        if number==0:
            record['immediate_native_state']={k:v.copy()for k,v in state.items()};record['raw_contact_immediate']=dict(captured=True,ncon=count,contacts=[raw]*count)
        sink.bind_active_record(lambda:record)
        normal_refused=original_refused=False
        with boundary.OutputBoundary(FIX,sink.charge):
            try:(output/'NORMAL_MUST_NOT_EXIST').write_bytes(b'x')
            except AssertionError as e:assert 'BYTE_GRANT_EXPIRED'in str(e);normal_refused=True
            else:raise AssertionError('EXPIRED_NORMAL_WRITE_ACCEPTED')
            if number==0:
                with sink.original_failed_path.open('xb')as f:np.savez_compressed(f,**state);f.flush()
            else:
                try:
                    with sink.original_failed_path.open('xb')as f:np.savez_compressed(f,**state)
                except AssertionError as e:assert 'NO_ORIGINAL_FAILED_FILE_OUTSIDE_RETURNED_STEP'in str(e);original_refused=True
                else:raise AssertionError('UNKNOWN_ORIGINAL_FAILED_FILE_OPENED')
                assert not sink.original_failed_path.exists()
            receipt=sink(record)
        assert normal_refused and quota.grant==expired and receipt['complete_available_diagnostics']
        if number==0:assert receipt['original_failed_npz_all_bits_readback']and len(receipt['file_SHA256'])==5
        else:assert original_refused and receipt['missing_state_names']==['immediate_native_state']and receipt['original_failed_npz_present']is False
        metadata=Path(receipt['metadata_path']);assert metadata.stat().st_size<=p.metadata_upper
        profiles.append(dict(synthetic_status_label=status,synthetic_contacts_per_buffer=count,metadata_bytes=metadata.stat().st_size,conditional_metadata_upper=p.metadata_upper,cold_reservation=p.reservation,actual_quota_hold_proof=hold,original_failed_file_refused_before_open=original_refused,normal_expired_grant_refused_before_open=True,original_grant_unchanged=True,receipt=receipt,cumulative_emitted=sum(sink.emitted.values()),reserved_debit=p.reservation-sink.remaining,write_interceptions=sink.write_checks))
        sink.poisoned=True;quota.grant=None;quota.release(KEY);assert not quota.holds
    assert int(__import__('subprocess').check_output(['du','-sx','-B1',str(FIX)]).split()[0])<=pre['maximum_IO_fixture_allocated']
    assert not any(n in sys.modules for n in ['mujoco','torch','jax','scipy'])
    return dict(filesystem_checks_passed=True,scope='FULL_FIVE_FILE_SAME_FORMAT_EXCEPTION_IO_AND_SMALL_UNKNOWN_PROFILE_SYNTHETIC_NOT_PHYSICAL',profiles=profiles,fixture_cleanup_manifest=manifest(),census_snapshots=census.snapshots,numpy_version=np.__version__,numpy_internal_work_unknown=True,actual_original_quota_and_OutputBoundary=True,original_sixfield_NPZ_and_typed_JSON_unchanged=True,source_catalog_error_model_bounds_qualified=False,full_normal_plus_failure_capacity_qualified=False,original_Source_model_native_NLP_replay_scientific_audit_calls=0,formal_remaining=48,physical_authorized=False,new_global_credit=0)
if __name__=='__main__':
    try:result=execute()
    except BaseException as e:result=dict(filesystem_checks_passed=False,first_error=repr(e),fixture_cleanup_manifest=manifest(),no_blind_retry=True,physical_authorized=False)
    print(json.dumps(result,separators=(',',':'),allow_nan=False))
