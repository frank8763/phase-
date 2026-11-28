"""One CPU5 source/record width readout, no model or original audit execution."""
import ast,gzip,hashlib,json,os,time
from pathlib import Path
from schema import *
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
INPUTS=['runs/v2176_sccr_common_plant_component/components/SCCR/actual/physics','runs/v2180_fresh_projection_component/components/PROJ/actual/physics']
SOURCES=['experiments/v858_nav2_verified/vehicle.py','experiments/v2266_driver_exec_guard_join/driver.py','experiments/v2266_driver_exec_guard_join/navigation.py','experiments/v1691_dwa_receding_navigation/error_stop.py','experiments/v1694_shared_observation_closure/contract.py','experiments/v733_early_low_translation_scan/sensor_model.py','runtime/mk-mini/training/phase14_lidar_depth_nav/envs/phase14_sensor_utils.py','experiments/v2254_normal_support_capture/normal_contract.py','experiments/v2251_cold_recording_adoption/driver_binding.py','experiments/v2231_all_exception_capture/observer.py']
def sha(raw):return hashlib.sha256(raw).hexdigest()
def safe(path):
    p=R/path;assert p.is_relative_to(R)
    for q in [p,*p.parents]:
        if q==R.parent:break
        assert not q.is_symlink()
    return p
def main():
    assert os.sched_getaffinity(0)=={5};start=time.monotonic();witness=[]
    for name in SOURCES:
        p=safe(name);raw=p.read_bytes();tree=ast.parse(raw);rows=[]
        for n in ast.walk(tree):
            if isinstance(n,(ast.FunctionDef,ast.ClassDef))and n.name in {'scan','step','complete','corrupt','get_lidar_features','before_actual','attach_initial','exception_chain','prefix_and_closure_bytes'}:
                rows.append(dict(name=n.name,line=n.lineno,end_line=n.end_lineno,AST_sha256=sha(ast.dump(n,include_attributes=False).encode())))
        witness.append(dict(path=name,bytes=len(raw),sha256=sha(raw),AST=rows))
    vehicle=ast.parse(safe(SOURCES[0]).read_bytes());scan=next(n for cl in vehicle.body if isinstance(cl,ast.ClassDef)and cl.name=='Vehicle'for n in cl.body if isinstance(n,ast.FunctionDef)and n.name=='scan')
    packet=next(n for n in ast.walk(scan)if isinstance(n,ast.Call)and isinstance(n.func,ast.Name)and n.func.id=='dict'and {k.arg for k in n.keywords}==set(SENSOR_KEYS));assert [k.arg for k in packet.keywords]==list(SENSOR_KEYS)
    assert any(isinstance(n,ast.Call)and ast.unparse(n.func)=='get_lidar_features'and any(k.arg=='num_rays'and isinstance(k.value,ast.Constant)and k.value.value==32 for k in n.keywords)for n in ast.walk(scan))
    samples=[]
    for root in INPUTS:
        inputs={};records={}
        for name in ['SENSORS.json.gz','BODY_COMMANDS.json']:
            p=safe(root+'/'+name);raw=p.read_bytes();before=p.stat();value=json.loads(gzip.decompress(raw)if name.endswith('.gz')else raw);after=p.stat();assert(before.st_dev,before.st_ino,before.st_mtime_ns,before.st_size)==(after.st_dev,after.st_ino,after.st_mtime_ns,after.st_size)
            inputs[str(p.relative_to(R))]=dict(bytes=len(raw),sha256=sha(raw));records[name]=value
        sensor_rows=records['SENSORS.json.gz'];commands=records['BODY_COMMANDS.json'];bad=[];sensor_width=[];command_width=[]
        for kind,data,check,out in [('sensor',sensor_rows,sensor,sensor_width),('command',commands,command,command_width)]:
            for i,row in enumerate(data):
                try:out.append(check(row))
                except (AssertionError,ValueError,TypeError)as e:bad.append(dict(kind=kind,index=i,error=str(e)))
        ticks=[r['native_tick']for r in sensor_rows];ordered=all(a<b for a,b in zip(ticks,ticks[1:]));count_upper=len(sensor_rows)<=len(commands)//5+2
        samples.append(dict(source_root=root,inputs=inputs,saved_sensor_rows=len(sensor_rows),saved_command_rows=len(commands),row_schema_violations=bad,strict_tick_order=ordered,count_upper_checked=count_upper,max_sensor_compact=max((v['compact']for v in sensor_width),default=0),max_sensor_default=max((v['default']for v in sensor_width),default=0),max_command_compact=max((v['compact']for v in command_width),default=0),max_command_indented=max((v['indented_singleton']for v in command_width),default=0),max_float_text=max([v['max_float_text']for v in sensor_width+command_width]or[0]),scientific_outcome_reaudited=False,raw_input_not_rearchived_or_deleted=True))
    # Fixed encoder-only cases, not physical states or controller requests.
    tiny=float.fromhex('0x1.0000000000001p-1022');large=-float.fromhex('0x1.fffffffffffffp+1023')
    row=dict(native_tick=60000,time=600.,xy=[large,large],yaw=large,ranges=[tiny]*32,raw_lidar=[tiny]*32);positive=[sensor(row),command([large]*5+[False])];negative=[]
    cases=[('extra_sensor_key',dict(row,actor_truth=[0,0])),('wrong_ray_count',dict(row,ranges=[0.]*31)),('bad_tick',dict(row,native_tick=60001)),('nonfinite',dict(row,yaw=float('nan')))]
    for label,bad in cases:
        try:sensor(bad)
        except (AssertionError,ValueError):negative.append(label)
        else:raise AssertionError('NEGATIVE_ACCEPTED:'+label)
    try:command([0.]*6)
    except AssertionError:negative.append('bool_slot_is_float')
    else:raise AssertionError('COMMAND_BOOL_NEGATIVE_ACCEPTED')
    assert len(negative)==5
    all_saved=all(not v['row_schema_violations']and v['strict_tick_order']and v['count_upper_checked']for v in samples)
    print(json.dumps(dict(scope='SOURCE_BOUND_RECORD_BYTE_SCHEMA_NOT_PLANT_OR_FUTURE_CAPACITY_QUALIFICATION',source_AST_checks_passed=True,source_witnesses=witness,source_closed_sensor_keys=list(SENSOR_KEYS),floats_per_sensor=68,raw_and_corrupted_rays_each=32,declared_bounds=dict(float_text_acceptance=24,sensor_compact=SENSOR_COMPACT_UPPER,sensor_default=SENSOR_DEFAULT_UPPER,command_compact=COMMAND_COMPACT_UPPER,command_default=COMMAND_DEFAULT_UPPER,command_indented_singleton=COMMAND_INDENTED_SINGLETON_UPPER,old_sensor4096_and_command256_unchanged=True),samples=samples,all_saved_rows_schema_passed=all_saved,encoder_only_positive=positive,negative=negative,future_all_f64_text_theorem_or_actual_source_binary_qualified=False,exception_chain_text_and_capture_error_repr_bound_qualified=False,normal_contact_API_model_semantics_qualified=False,complete_recording_worst_capacity_qualified=False,old_Source_query_replay_or_scientific_audit_not_invoked=True,original_source_model_numeric_native_replay_audit=0,formal48_executed=0,new_global_credit=0,wall_s=time.monotonic()-start),separators=(',',':')))
if __name__=='__main__':main()
