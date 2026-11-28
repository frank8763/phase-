"""Actual coupled serializer filesystem IO; all vehicle data explicitly fixtures."""
import ast,gzip,hashlib,importlib.util,json,os,resource,signal,struct,sys,time,types,zipfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;S=R/'runs/v2152_weekend_research_program';FIX=R/'runs/v2260_quiescent_close_filesystem'
sys.path[:0]=[str(C),str(R/'experiments/v2257_coupled_capture_driver'),str(R)]
os.environ['PHASE_FILTER_METHOD']='PSF'
from capture_join import CoupledCapture
from close_debit import QuiescentCloseDebit
from experiments.v2255_combined_prefix_reservation.combined import CombinedPrefixReservation,KEY
from experiments.v2254_normal_support_capture.normal_contract import Envelope
from experiments.v2247_planned_exception_channel.channel import KEY as ERROR_KEY,plan
from experiments.v2242_current_census_binding.census import CurrentCensus

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(path,name):
    sp=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
def extract(path,owner,name,namespace):
    tree=ast.parse(path.read_bytes());body=tree.body if owner is None else next(n for n in tree.body if isinstance(n,ast.ClassDef)and n.name==owner).body
    fn=next(n for n in body if isinstance(n,ast.FunctionDef)and n.name==name)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(path),'exec'),namespace)
    return namespace[name]
def independent_npz(path,expected):
    result={}
    with zipfile.ZipFile(path)as z:
        assert set(z.namelist())=={k+'.npy'for k in expected}
        for key,array in expected.items():
            raw=z.read(key+'.npy');assert raw[:6]==b'\x93NUMPY';version=tuple(raw[6:8]);assert version in ((1,0),(2,0))
            width=2 if version==(1,0)else 4
            length=int.from_bytes(raw[8:8+width],'little');offset=8+width+length
            header=ast.literal_eval(raw[8+width:offset].decode('latin1'));payload=raw[offset:]
            assert header['descr']==array.dtype.str and header['shape']==array.shape and header['fortran_order']is False
            assert payload==array.tobytes();result[key]=dict(shape=list(array.shape),payload_bytes=len(payload),payload_sha256=hashlib.sha256(payload).hexdigest())
    return result
def manifest():
    result=[]
    for p in sorted(FIX.rglob('*')):
        assert not p.is_symlink()
        if p.is_file():
            st=p.stat();result.append(dict(path=str(p.relative_to(R)),bytes=st.st_size,allocated=st.st_blocks*512,sha256=sha(p),mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino,nlink=st.st_nlink))
    return result

def main():
    assert os.sched_getaffinity(0)=={5};signal.alarm(180);resource.setrlimit(resource.RLIMIT_AS,(4*1024**3,)*2)
    assert not any(n in sys.modules for n in ['mujoco','torch','jax','scipy'])
    import numpy as np
    pre=json.loads((S/'QUIESCENT_CLOSE_IO_CHECKPOINT.json').read_bytes())['precharge'];name,h=next(iter(pre['input'].items()));source=R/name;assert sha(source)==h
    with np.load(source,allow_pickle=False)as z:initial={k:z[k].copy()for k in z.files}
    assert {k:list(v.shape)for k,v in initial.items()}==pre['input_shapes']
    initial['qvel'].view(np.uint64).flat[10]=0x7ff8000000001234
    initial['qvel'].view(np.uint64).flat[11]=0x8000000000000000
    original_vehicle=R/'experiments/v858_nav2_verified/vehicle.py';instrumentation=R/'experiments/v855_renewal_worker/instrumentation.py'
    namespace=dict(np=np,Path=Path,json=json,gzip=gzip)
    namespace['dump']=extract(instrumentation,None,'dump',namespace)
    original_finish=extract(original_vehicle,'Vehicle','finish',namespace)
    mod=load(R/'experiments/v2257_coupled_capture_driver/granted_quota.py','V2260_original_quota');census=CurrentCensus(FIX);measure_times=[];real_measure=census.measure
    def measured(output,limits):
        start=time.monotonic();value=real_measure(output,limits);measure_times.append(time.monotonic()-start);return value
    census.measure=measured;census.install(mod)
    boundary=load(R/'experiments/v1436_pathlib_control_rename/bounded_io.py','V2260_original_IO_boundary')
    limits=dict(storage_limit_bytes=16106127360,maximum_task_evidence_bytes=234881024,remaining_archive_download_reserve_bytes=285212672,root_reserve_bytes=536870912)
    profiles=[];fsyncs=[];original_fsync=os.fsync
    def fsync(fd):
        path=Path('/proc/self/fd',str(fd)).readlink();assert str(path).startswith(str(FIX))
        original_fsync(fd);fsyncs.append(str(path))
    os.fsync=fsync
    try:
        for label,n,gap,fault in [('normal',2400,False,False),('initial_only',0,False,False),('available_gap',2400,True,False),('Nplus1_fault',1,False,True)]:
            output=FIX/label;physics=output/'physics';assert physics.is_dir()and not list(physics.iterdir())
            quota=mod.EvidenceQuota(FIX,limits);quota.bind_external_names([]);quota.write_enforcement_active=True
            exception=plan(53,catalog_upper=1048576,error_text_upper=1048576);quota.hold(ERROR_KEY,exception.reservation)
            combined=CombinedPrefixReservation(quota,Envelope(53,(0,),tuple(range(26)),69,480,464))
            cold_holds=dict(quota.holds);assert len(cold_holds)==2
            frame=[(0,21,'ground_support',-.0012345678901234567)]*69
            rows=[dict(time=float(initial['time']),**{k:initial[k].copy()for k in ['qpos','qvel','ctrl','mocap_pos','mocap_quat']},clearance=.2,self_margin=.01)for _ in range(n)]
            contacts=[frame]*(n+1)
            if gap:contacts.append([(21,22,'robot_obstacle_penetration',float('nan'))]*68900)
            sensors=[dict(native_tick=k,time=float(initial['time']),xy=[0.,0.],yaw=0.,ranges=[3.]*32,raw_lidar=[1.]*32)for k in range(0,n+1,5)]
            vehicle=types.SimpleNamespace(out=physics,rows=rows,contacts=contacts,commands=[[0.,.08,0.,.08,0.,False]for _ in range(n)],sensor_rows=sensors,count=n+(1 if gap else 0),bad=0,min_clear=.2,min_self=.01,d=types.SimpleNamespace(**{k:v.copy()for k,v in initial.items()}),audit=types.SimpleNamespace(native_count=n),first_detection=None,discovered_travel=0.,case=dict(goal_xy=[0.,0.]),body=lambda:(0.,0.,0.,0.,0.))
            vehicle.finish=types.MethodType(original_finish,vehicle)
            capture=CoupledCapture(quota,np,{k:v.copy()for k,v in initial.items()},combined)
            if gap:
                # Static serializer profile only, not fake integrations. Full
                # failed frame was preheld before exposing any output callback.
                combined.canonical_gap=True;combined.rows=n
            else:
                pending=capture.update(vehicle);combined.rows=n;combined.actual_pending=pending
                combined._reserve(combined._required(n,pending,0))
            quota.grant=dict(owner_pid=os.getpid(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),expires_monotonic=time.monotonic()-1)
            combined.seal_actual(inside_native=False);assert quota.grant is None
            close=QuiescentCloseDebit(quota,combined,vehicle,initial,np,deadline=time.monotonic()+170)
            original_release=quota.release;release_checks=[];sync_start=len(fsyncs)
            def release(key):
                if key==KEY:
                    assert str(physics)in fsyncs[sync_start:] and str(output)in fsyncs[sync_start:]
                    release_checks.append('after_files_and_directories')
                return original_release(key)
            quota.release=release
            def charge(path,size):
                if fault and Path(path).name=='FULL_STATE_NPLUS1.npz':raise OSError('V2260_INJECTED_BEFORE_NPLUS1_CREATE')
                return close.charge(path,size)
            caught=None;summary=None
            negative_checks=[]
            if label=='normal':
                for negative in ['unregistered_path','oversize']:
                    probe=QuiescentCloseDebit(quota,combined,vehicle,initial,np,deadline=time.monotonic()+170)
                    hold_before=dict(quota.holds)
                    try:
                        with probe,quota.spend(KEY):
                            if negative=='unregistered_path':probe.charge(output/'MUST_NOT_EXIST',0)
                            else:
                                target=next(iter(probe.caps));probe.charge(target,probe.caps[target]+1)
                    except AssertionError:pass
                    else:raise AssertionError('NEGATIVE_PROTECTED_CLOSE_ACCEPTED')
                    assert quota.holds==hold_before and not(output/'MUST_NOT_EXIST').exists()and not probe.emitted
                    negative_checks.append(negative)
            measurements_before=len(measure_times);close_start=time.monotonic()
            with close,boundary.OutputBoundary(FIX,charge):
                try:summary=capture.finish_all(vehicle)
                except OSError as error:
                    assert fault and 'V2260_INJECTED'in str(error);caught=repr(error)
            protected_census_calls=len(measure_times)-measurements_before;assert protected_census_calls==1
            protected_wall=time.monotonic()-close_start
            if fault:
                assert caught and KEY in quota.holds and ERROR_KEY in quota.holds and not quota.spending
                assert not(output/'FULL_STATE_NPLUS1.npz').exists() and combined.capture_saved and not combined.Nplus1_saved
                assert str(physics)in fsyncs[sync_start:] and str(output)in fsyncs[sync_start:]
                try:capture.finish_all(vehicle)
                except AssertionError:pass
                else:raise AssertionError('IO_SAVE_RETRY_ACCEPTED')
                assert not release_checks
            else:
                assert release_checks==['after_files_and_directories']and KEY not in quota.holds and quota.holds[ERROR_KEY]==exception.reservation
                assert capture.canonical_complete is(not gap)
                if gap:assert not(output/'FULL_STATE_NPLUS1.npz').exists() and combined.capture_saved
            independent={}
            if n:
                expected={k:np.asarray([row[k]for row in rows])for k in rows[0]};independent['trace']=independent_npz(physics/'NATIVE_TRACE.npz',expected)
            if not gap and not fault:
                expected={k:np.concatenate([initial[k][None],np.asarray([row[k]for row in rows])if rows else np.empty((0,)+initial[k].shape,dtype=initial[k].dtype)],axis=0)for k in initial}
                independent['Nplus1']=independent_npz(output/'FULL_STATE_NPLUS1.npz',expected)
            with gzip.open(physics/'CONTACTS.json.gz','rt')as f:decoded=json.load(f)
            assert len(decoded)==len(contacts) and all(len(a)==len(b)for a,b in zip(decoded,contacts))
            if gap:assert len(decoded[-1])==68900 and np.isnan(decoded[-1][0][3])
            with gzip.open(physics/'SENSORS.json.gz','rt')as f:assert json.load(f)==sensors
            assert json.loads((physics/'BODY_COMMANDS.json').read_bytes())==vehicle.commands
            profiles.append(dict(label=label,negative_checks=negative_checks,protected_census_calls=protected_census_calls,protected_wall_s=protected_wall,close_debit=close.summary(),all_vehicle_counts_are_static_IO_fixture_fields=True,fixture_rows=n,fixture_contact_frames=len(contacts),synthetic_failed_contacts=68900 if gap else 0,original_native_calls=0,cold_holds=cold_holds,exception_token_unchanged=True,canonical_complete=capture.canonical_complete,available_prefix_saved=all((physics/k).exists()for k in ['BODY_COMMANDS.json','CONTACTS.json.gz','SENSORS.json.gz']),fault=caught,failed_save_retained_combined_hold=fault and KEY in quota.holds,release_order=release_checks,fsync_events=fsyncs[sync_start:],independent_NPY_payload_SHA=independent))
            if KEY in quota.holds:original_release(KEY)
            original_release(ERROR_KEY);assert not quota.holds
    finally:os.fsync=original_fsync
    assert not any(n in sys.modules for n in ['mujoco','torch','jax','scipy'])
    return dict(filesystem_checks_passed=True,scope='NEW_COUPLED_ORIGINAL_SERIALIZER_FS_WITH_STATIC_ARRAY_REPLICAS_NOT_PHYSICS',profiles=profiles,fixture_cleanup_manifest=manifest(),actual_quota_OutputBoundary_original_Vehicle_finish_and_dump_AST=True,census_measurements=len(census.snapshots),census_total_wall_s=sum(measure_times),census_max_wall_s=max(measure_times),new_quiescent_close_revision=True,last_census=census.snapshots[-1],numpy_version=np.__version__,numpy_internal_work_unknown=True,new_capture_directory_fsync_before_Nplus1_fault=True,available_prefix_saved_flag_corrected=True,old_normal_formats_unchanged=True,original_Source_NLP_model_native_replay_scientific_audit=0,formal48_executed=0,physical_authorized=False,new_global_credit=0)
if __name__=='__main__':
    try:result=main()
    except BaseException as error:result=dict(filesystem_checks_passed=False,first_error=repr(error),fixture_cleanup_manifest=manifest(),no_blind_retry=True,physical_authorized=False)
    print(json.dumps(result,separators=(',',':'),allow_nan=False))
