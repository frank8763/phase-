"""One actual archived packet join and AST checks; no original function execution."""
import ast
import copy
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import textwrap
from contract import BLOCKS,UNITS,packet,digest

R=Path(__file__).resolve().parents[2]
S=R/'runs/v2152_weekend_research_program'
P=R/'runs/v2176_sccr_common_plant_component/components/SCCR/actual'
OUT=S/'COMMON_UNION_PRODUCER_SOURCE_AND_SAVED.json'
PINS={'SCCR_UNION_000000.json':'db299c20249740bd0f6378f20936de0c88945b5af15a58262df5daa3a4ab2601',
      'SCCR_UNION_PUBLIC_ROUTE.json':'e119800b46a981a9e98cefaae266444b496401a97c6afdff758389a0b12a20ee'}

def execute():
    assert os.sched_getaffinity(0)=={0} and not OUT.exists()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('SOURCE_SAVED60S')))
    signal.alarm(60)
    inputs={};saved={}
    for name,pin in PINS.items():
        raw=(P/name).read_bytes(); assert len(raw)<=2097152 and hashlib.sha256(raw).hexdigest()==pin
        inputs[str((P/name).relative_to(R))]=pin;saved[name]=json.loads(raw)
    original=R/'experiments/v2176_sccr_common_plant_component/union_sampler.py'
    new=Path(__file__).with_name('union_sampler.py')
    a=original.read_text();b=new.read_text();compile(b,str(new),'exec') # syntax only
    def fragment(text,start,end):
        return ast.dump(ast.parse(textwrap.dedent(text[text.index(start):text.index(end,text.index(start))])),include_attributes=False)
    assert fragment(a,"  names=['qpos'",'  packet=dict(')==fragment(b,"  names=['qpos'",'  proof=dict(')
    assert fragment(a,"  assert all(np.array_equal(before",'  record=dict(')==fragment(b,"  assert all(np.array_equal(before",'  record=dict(')
    tree=ast.parse(b)
    loops=[n for n in ast.walk(tree) if isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id=='d']
    assert len(loops)==1 and ast.literal_eval(loops[0].iter)==[107]
    assert 'predict(186' not in b and 'residual=predict' not in b and '.route.propose' not in b
    depth=R/'experiments/v2176_sccr_common_plant_component/depth.py'
    assert 'k in [0,5,10]' in depth.read_text() # downstream gate is STILL PRESENT
    record=saved['SCCR_UNION_000000.json'];old=record['sensor_packet'];proof=copy.deepcopy(old['producer_proof'])
    assert len(record['observation186'])==186 and digest(old)==record['sensor_packet_sha256']
    args=dict(receipt=copy.deepcopy(record['receipt']),route=saved['SCCR_UNION_PUBLIC_ROUTE.json']['original_virtual_rear_path'],
              goal=old['goal_xy'],waypoint=old['wp_index'],previous=dict(virtual_action=old['previous_body_command'],units=UNITS,commit=None,episode_id=proof['episode_id']),
              applied_rows=[],episode_id=proof['episode_id'],blocks={k:old[k] for k in BLOCKS},producer_proof=proof)
    joined=packet(**args)
    assert joined==old and digest(joined)==record['sensor_packet_sha256'], 'REAL_SAVED_PACKET_JOIN_DIFF'
    sensor_sha={name:hashlib.sha256(struct.pack('<'+'f'*len(value),*value)).hexdigest() for name,value in args['blocks'].items()}
    negatives=[]
    def reject(name,mutate):
        p=copy.deepcopy(args);mutate(p)
        try:packet(**p)
        except (AssertionError,ValueError,TypeError,KeyError,OverflowError):negatives.append(name)
        else:raise AssertionError('EXPECTED_REFUSAL:'+name)
    reject('body_history_units',lambda p:p['previous'].update(units='body_m_s_and_rad_s_and_stale_flag'))
    reject('foreign_episode',lambda p:p['previous'].update(episode_id='OTHER'))
    reject('uncommitted_initial_action',lambda p:p['previous'].update(virtual_action=[.1,0.]))
    reject('initial_fabricated_commit',lambda p:p['previous'].update(commit={}))
    reject('missing_depth15',lambda p:p['blocks'].pop('phase17_depth15'))
    reject('padded_depth24',lambda p:p['blocks'].update(rendered_depth24=[0.]*23))
    reject('hidden_truth_block',lambda p:p['blocks'].update(actor_phase=.1))
    reject('sensor_nonfinite',lambda p:p['blocks']['phase6_lidar32'].__setitem__(0,float('nan')))
    reject('foreign_receipt',lambda p:p['receipt'].update(packet_sha256='0'*64))
    reject('scan_origin',lambda p:p['receipt']['scan'].update(native_tick=5))
    reject('invalid_gear',lambda p:p['route'][0].__setitem__(3,0))
    reject('waypoint_outside_route',lambda p:p.update(waypoint=len(p['route'])))
    reject('unrecorded_initial_prefix',lambda p:p.update(applied_rows=[{}]))
    files=[original,depth,new,Path(__file__),Path(__file__).with_name('contract.py'),Path(__file__).with_name('PROTOCOL.md')]
    return dict(scope='NEW_SHARED_PRODUCER_SOURCE_INTEGRATION_ONE_REAL_SAVED_PACKET_NOT_LIVE_QUALIFICATION',
                created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
                source_and_saved_checks_passed=True,real_saved_frames=1,exact_packet_sha256=digest(joined),
                sensor_block_f32_sha256=sensor_sha,fixed_negative_cases=negatives,
                common_route_injected=True,original_sensor_and_waypoint_AST_exact=True,
                original_state_preservation_and_private_record_AST_exact=True,
                producer_actor_dimensions=[107],controller_residual_actor_dimension=186,
                new_sampler_imports_constructors_or_capture_calls=0,
                noninitial_virtual_commit_validation_executed=False,raw_virtual_forward_mapping_authenticity_proven=False,
                retained_depth_tick_gate=[0,5,10],longer_camera_lifecycle_qualified=False,
                common_driver_source_context_frontend_history_bindings_complete=False,
                original_Source_model_NN_renderer_FFI_physics_replay_audit=0,
                physical_launch_authorized=False,old120_20_new8_unchanged=True,
                inputs_SHA256=inputs,source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files})

if __name__=='__main__':
    try:result=execute()
    except BaseException as error:result=dict(first_error=repr(error),source_and_saved_checks_passed=False,no_blind_retry=True)
    raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n';assert len(raw)<=8192
    with OUT.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:result[k] for k in ('source_and_saved_checks_passed','real_saved_frames','first_error') if k in result}))
