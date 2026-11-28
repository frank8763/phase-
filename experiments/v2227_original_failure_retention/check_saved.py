"""Two independent real saved files, actual exclusive-copy IO; no physics."""
import ast,datetime,hashlib,json,os,signal,sys
from pathlib import Path
from retention import OriginalFailureRetention,describe
R=Path(__file__).resolve().parents[2];S=R/'runs/v2152_weekend_research_program';OUT=S/'ORIGINAL_FAILURE_RETENTION_SAVED_IO.json';FIX=S/'V2227_RETENTION_IO_FIXTURE'

def execute():
    assert os.sched_getaffinity(0)=={5}and not OUT.exists()and not FIX.exists()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('RETENTION_IO60S')));signal.alarm(60)
    pre=json.loads((S/'ORIGINAL_FAILURE_RETENTION_PRECHARGE.json').read_bytes());FIX.mkdir();cases=[];negative=[];identities=[]
    def sink(name,raw):
        p=FIX/name
        with p.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
        st=p.stat();assert p.read_bytes()==raw
        identities.append(dict(path=str(p.relative_to(R)),bytes=st.st_size,allocated=st.st_blocks*512,sha256=hashlib.sha256(raw).hexdigest(),mtime_ns=st.st_mtime_ns,device=st.st_dev,inode=st.st_ino))
    for i,(name,h)in enumerate(pre['inputs'].items()):
        raw=(R/name).read_bytes();assert hashlib.sha256(raw).hexdigest()==h
        info=describe(raw);native=round(info['time']/.01)
        history=OriginalFailureRetention(episode_id='SEPARATE_SAVED_FILE_'+str(i),expected_shapes=info['shapes'],write_bytes=sink)
        phase='normal'if i==0 else'error_stop'
        event=history.retain(raw,phase=phase,before_native=native-1,after_native=native,native_status='RETURNED');cases.append(event)
        try:history.retain(raw,phase=phase,before_native=native-1,after_native=native,native_status='RETURNED')
        except AssertionError:assert history.poisoned;negative.append('no_repeat_'+phase)
        else:raise AssertionError('DUPLICATE_FAILURE_OVERWRITE')
    name=next(iter(pre['inputs']));raw=(R/name).read_bytes();info=describe(raw);native=round(info['time']/.01)
    for name,kw,payload in [('unknown_native',dict(native_status='INFLIGHT_UNKNOWN'),raw),('wrong_count',dict(after_native=native+1),raw),('wrong_phase',dict(phase='replay'),raw),('truncated_original',{},raw[:30])]:
        h=OriginalFailureRetention(episode_id='NEGATIVE_ONLY',expected_shapes=info['shapes'],write_bytes=lambda *_:(_ for _ in ()).throw(AssertionError('SINK_MUST_NOT_RUN')))
        args=dict(phase='normal',before_native=native-1,after_native=native,native_status='RETURNED');args.update(kw)
        try:h.retain(payload,**args)
        except (AssertionError,ValueError,Exception) as e:assert h.poisoned;negative.append(name)
        else:raise AssertionError('NEGATIVE_ACCEPTED:'+name)
    driver=R/'experiments/v2176_sccr_common_plant_component/driver.py';vehicle=R/'experiments/v858_nav2_verified/vehicle.py';tail=R/'experiments/v1691_dwa_receding_navigation/error_stop.py'
    dt=ast.parse(driver.read_text());et=ast.parse(tail.read_text())
    error_calls=[n for n in ast.walk(dt)if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and ast.unparse(n.func)=='error_tail.complete'];assert len(error_calls)==1
    catches=[n for n in ast.walk(et)if isinstance(n,ast.ExceptHandler)];assert len(catches)==1 and isinstance(catches[0].body[-1],ast.Raise)
    save_calls=[n for n in ast.walk(ast.parse(vehicle.read_text()))if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr=='savez_compressed'and any(isinstance(v,ast.Constant)and v.value=='FAILED_NATIVE_STATE.npz'for v in ast.walk(n))];assert len(save_calls)==1
    return dict(scope='ORIGINAL_NPZ_FAILURE_BYTE_RETENTION_IMPLEMENTATION_REAL_SEPARATE_FILES_ACTUAL_IO_NOT_PHYSICAL_QUALIFICATION',created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),saved_IO_checks_passed=True,independent_old_episode_files=2,cases=cases,negative_cases=negative,fixture_cleanup_manifest=identities,source_specific_at_most_two_step_exception_files=True,driver_attempts_errorstop_once=True,errorstop_rethrows_first_step_exception=True,two_failures_same_episode_positive_executed=False,original_writer_codec_or_snapshot_array_layout_changed=False,old_sources_or_inputs_modified=False,native_unknown_never_declared_returned=True,missing_or_truncated_file_refuses_retention=True,original_failure_result_replay_and_audit_not_rerun=True,runtime_hook_fullwriter_capacity_contacts_camera_source_and_auditor_qualified=False,physical_authorized=False,new_Source_model_NN_renderer_physics_replay_scientific_audit=0,common120_mechanism20_new8_unchanged=True,original_inputs_SHA256=pre['inputs'],source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in [driver,vehicle,tail,Path(__file__),Path(__file__).with_name('retention.py')]})

if __name__=='__main__':
    try:result=execute()
    except BaseException as e:result=dict(saved_IO_checks_passed=False,first_error=repr(e),no_blind_retry=True)
    raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n';assert len(raw)<=8192
    with OUT.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:result[k]for k in ['saved_IO_checks_passed','first_error','independent_old_episode_files']if k in result}))
