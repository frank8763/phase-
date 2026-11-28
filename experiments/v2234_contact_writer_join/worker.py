"""Actual IO join on independent saved-state templates and synthetic faults."""
import datetime,hashlib,importlib.util,json,os,signal,sys,time
from pathlib import Path
from types import SimpleNamespace
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';C=Path(__file__).resolve().parent
sys.path.insert(0,str(R));sys.path.append(str(R/'experiments/v2233_raw_contact_diagnostics'))
from observer import ContactExceptionCapture
from writer import ContactDiagnosticSink
from quota_binding import create,allocated
from experiments.v2231_all_exception_capture.reserved_sink import KEY,TOTAL
from experiments.v2233_raw_contact_diagnostics.metadata_bits import decode,bits,unbits
OUT=S/'CONTACT_WRITER_JOIN_FILESYSTEM.json';FIX=S/'V2234_CONTACT_WRITER_FIXTURE'

class Injected(RuntimeError):pass
class SyntheticStep:
    def __init__(self,state,unknown):
        self.d=SimpleNamespace(**{k:v.copy()for k,v in state.items()if k!='time'},time=float(state['time']))
        self.d.contact=[SimpleNamespace(geom1=0,geom2=1,dist=unbits('7ff8000000001234'),pos=[float('inf'),-0.,1.])];self.d.ncon=1
        self.geoms=[dict(geom_id=0,category='support'),dict(geom_id=1,category='robot')]
        self.catalog=SimpleNamespace(audit=lambda:dict(root_body_id=1,robot_body_ids=[1],geoms=self.geoms))
        self.count=0;self.rows=[];self.contacts=[];self.calls=0;self.unknown=unknown;self.error=Injected('SYNTHETIC_UNKNOWN'if unknown else'SYNTHETIC_RETURNED_COUNT_GAP')
    def native(self):
        self.calls+=1;self.d.time+=.01
        if self.unknown:
            self.d.qvel.view('uint64').flat[0]=0x7ff8000000005678
            raise self.error
    def step(self,*args):
        self.native()
        # Explicit synthetic exception before canonical count/row append.
        raise self.error

def manifest():
    rows=[]
    if FIX.exists():
        for p in sorted(FIX.rglob('*')):
            assert not p.is_symlink()
            if p.is_file():
                st=p.stat();rows.append(dict(path=str(p.relative_to(R)),bytes=st.st_size,allocated=st.st_blocks*512,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino))
    return rows

def execute():
    assert os.sched_getaffinity(0)=={5}and not OUT.exists()and not FIX.exists()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('CONTACT_JOIN_IO120S')));signal.alarm(120)
    import numpy as np
    pre=json.loads((S/'CONTACT_WRITER_JOIN_PRECHARGE.json').read_bytes());FIX.mkdir();profiles=[]
    source=R/'experiments/v1436_pathlib_control_rename/bounded_io.py'
    sp=importlib.util.spec_from_file_location('V2234_original_output_boundary',source);boundary=importlib.util.module_from_spec(sp);sp.loader.exec_module(boundary)
    for number,(name,h)in enumerate(pre['inputs'].items()):
        p=R/name;assert hashlib.sha256(p.read_bytes()).hexdigest()==h
        with np.load(p,allow_pickle=False)as saved:state={key:saved[key].copy()for key in saved.files}
        output=FIX/('independent_profile_'+str(number));output.mkdir()
        quota,census,quota_source,base=create(output)
        sink=ContactDiagnosticSink(quota,output=output,np=np,expected_shapes={k:v.shape for k,v in state.items()})
        hold=dict(quota.last);assert hold['unwritten_holds_bytes']==TOTAL
        expired=dict(owner_pid=os.getpid(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),expires_monotonic=time.monotonic()-1)
        quota.grant=dict(expired);toy=SyntheticStep(state,unknown=bool(number));phase=['normal']
        observer=ContactExceptionCapture(toy,phase=lambda:phase[0],write_complete_failure=sink)
        catalog_sha=observer.buffers.catalog_sha256
        toy.geoms[1]['category']='MUTATED_LIVE_FIXTURE_ALIAS'
        assert observer.buffers.catalog['geoms'][1]['category']=='robot'
        with boundary.OutputBoundary(output,sink.charge):
            try:(output/'NORMAL_WRITE_MUST_NOT_EXIST').write_bytes(b'no')
            except AssertionError as error:assert 'BYTE_GRANT_EXPIRED'in str(error)
            else:raise AssertionError('NORMAL_EXPIRED_WRITE_ACCEPTED')
            try:toy.step(.1,0.,False)
            except Injected as error:assert error is toy.error
            else:raise AssertionError('PRIMARY_EXCEPTION_MISSING')
        assert observer.poisoned and toy.calls==1 and not toy.rows and len(observer.failure_receipts)==1
        phase[0]='error_stop'
        try:toy.step(0.,0.,False)
        except AssertionError:pass
        else:raise AssertionError('NATIVE_AFTER_EXCEPTION')
        assert toy.calls==1 and quota.grant==expired
        receipt=observer.failure_receipts[0]
        metadata=decode(json.loads(Path(receipt['metadata_path']).read_bytes()))
        assert metadata['catalog_sha256']==catalog_sha and metadata['catalog_snapshot']['geoms'][1]['category']=='robot'
        assert metadata['raw_contact_final']['contacts'][0]['distance_f64_bits']=='7ff8000000001234'
        assert metadata['raw_contact_final']['contacts'][0]['position_f64_bits'][0]=='7ff0000000000000'
        assert metadata['raw_contact_final']['contacts'][0]['position_f64_bits'][1]=='8000000000000000'
        expected='INFLIGHT_UNKNOWN'if number else'RETURNED'
        assert metadata['native_status']==expected and receipt['native_status']==expected
        assert metadata['canonical_row_appended']is False and metadata['final_buffer_matches_original_check_appended_frame']is False
        if number:
            assert receipt['missing_state_names']==['immediate_native_state']
            assert metadata['count_consistent_with_known_return']is None
            assert observer.returned==0
        else:
            assert receipt['missing_state_names']==[] and metadata['count_consistent_with_known_return']is False
            assert observer.returned==1
        profiles.append(dict(original_input=name,original_input_sha256=h,fixture_only_not_trajectory_or_physical_contact=True,native_status_synthetic_label=expected,original_primary_identity_preserved=True,known_returned_counter_not_reclassified=True,frozen_catalog_survives_live_alias_mutation=True,NaN_Inf_negativezero_contact_bits_durable=True,actual_quota_hold_proof=hold,actual_allocation_census=census,manual_expired_grant_NOT_native_prepare=True,receipt=receipt,all_available_state_bits_readback_executed=True,typed_metadata_file_fsync_readback_executed=True,write_interceptions=sink.write_checks,preheld_debit=TOTAL-sink.remaining,original_canonical_rows=0,more_native_blocked=True))
        sink.poisoned=True;quota.grant=None;quota.release(KEY);assert not quota.holds
    assert allocated(FIX)<=pre['maximum_fixture_allocated']
    deps=[C/'worker.py',C/'writer.py',C/'observer.py',C/'contact_binding.py',C/'quota_binding.py',C/'PROTOCOL.md',R/'experiments/v2233_raw_contact_diagnostics/contacts.py',R/'experiments/v2233_raw_contact_diagnostics/metadata_bits.py',R/'experiments/v2232_reserved_writer_filesystem/cumulative_sink.py',R/'experiments/v2231_all_exception_capture/reserved_sink.py',R/'experiments/v2231_all_exception_capture/observer.py',source]
    return dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),scope='REAL_CONTACT_METADATA_STATE_RESERVED_IO_JOIN_SYNTHETIC_FAULTS_NO_ORIGINAL_MODEL',filesystem_join_checks_passed=True,profiles=profiles,fixture_allocated=allocated(FIX),fixture_cleanup_manifest=manifest(),actual_original_sixfield_NPZ_encoder_unchanged=True,normal_contact_trace_and_V2183_codec_unchanged=True,all_available_diagnostics_not_physical_continuation_authority=True,future_contact_capacity_cache_collision_freshness_full_driver_Source_replay_auditor_qualified=False,ordinary_outer_refusal_original200errorstop_not_modified=True,synthetic_Python_calls_not_original_native_integrations=True,actual_original_Source_factory_vehicle_model_NN_renderer_physics_replay_scientific_audit_calls=0,numpy_version=np.__version__,numpy_internal_native_work_unknown=True,original_inputs_unchanged=True,new_global_credit=0,original120_mechanism20_new8_unchanged=True,physical_authorized=False,source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in deps})

if __name__=='__main__':
    try:result=execute()
    except BaseException as error:result=dict(filesystem_join_checks_passed=False,first_error=repr(error),no_blind_retry=True,fixture_cleanup_manifest=manifest(),physical_authorized=False,original_model_Source_physics_replay_audit=0)
    raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n';assert len(raw)<=16384
    with OUT.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:result[k]for k in ['filesystem_join_checks_passed','first_error','fixture_allocated']if k in result}))
