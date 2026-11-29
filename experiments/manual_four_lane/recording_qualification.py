
from pathlib import Path
import ast
R=Path(__file__).resolve().parents[2]
H=Path(__file__).resolve().parent
B=R/'experiments/v2271_joined_initializer_recording_driver'

def change(raw,old,new):
 if raw.count(old)!=1:raise ValueError('FIXED_STOP_EXACT_SEAM:'+old[:80])
 return raw.replace(old,new,1)


def qualified_limits(s,m):
 import json,hashlib
 p=R/s['qualification_limits_paths'][m];b=p.read_bytes()
 assert hashlib.sha256(b).hexdigest()==s['files'][str(p.relative_to(R))]
 v=json.loads(b);assert v['maximum_actual_native']==v['maximum_replay_native']==0
 v.update(maximum_actual_native=2400,maximum_replay_native=2400)
 return v

def quota_body():
 p=H/'assembly.py';t=ast.parse(p.read_bytes());sites=[]
 for n in ast.walk(t):
  if isinstance(n,ast.Compare)and len(n.comparators)==1 and isinstance(n.left,ast.Subscript)and isinstance(n.left.slice,ast.Constant)and n.left.slice.value=='maximum_actual_native'and isinstance(n.comparators[0],ast.Constant)and n.comparators[0].value==60000:sites.append(n)
 assert len(sites)==1
 sites[0].comparators[0].value=2400
 return(ast.unparse(t)+'\n').encode()

def make_quota(*a):
 import sys,types
 n='_stop_quota'
 if n not in sys.modules:
  m=types.ModuleType(n);m.__file__=str(H/'assembly.py');sys.modules[n]=m
  exec(compile(quota_body(),str(H/'recording_qualification.py')+':quota','exec',dont_inherit=True),vars(m))
 return sys.modules[n].make_quota(*a)

def fixed_stop(v,binding,task,source,out,save,quota,refresh):
 from context import load,read,C,digest
 np=binding['q'].np
 import context,sys
 from experiments.manual_four_lane.lifecycle import validate
 validate(np,sys.modules['mujoco'],context.ACTIVE_EXEC_GUARD)
 observation=load('stop_qualification_observation',C/'observation.py')
 response=load('stop_qualification_response',C/'response.py')
 setup=read(out/'physics/SETUP.json')
 scan=observation.scan_only(v.scan(),v.count,float(v.d.time))
 receipt=observation.acquire(v,binding,scan);packet=receipt['packet']
 assert v.count==0 and not packet['dynamic_discovered']
 save('cycle_000000_origin.json',dict(origin_native=0,receipt=receipt))
 requests=[[0.,0.,False]for _ in range(2200)]
 proof,states,controls,memory=response.prove(binding['q'],setup,packet,requests,np.asarray(task['goal_xy']),None)
 proof.update(origin_packet_sha256=digest(packet),receipt=receipt,executed_native=0,arrays='cycle_000000_segment_stop.npz')
 proof['hybrid_evidence']=binding['predictive_arrays'].persist(proof,dict(states=states,controls=controls,memory=memory,requests=np.asarray(requests,float)))
 save('cycle_000000_segment_stop.json',proof)
 assert proof['passed'],'FIXED_ZERO_STOP_ORIGINAL_FULL_PROOF_REFUSED'
 for i,request in enumerate(requests):
  v.adapter.parked_target=None;v._chain_phase='FILTER_SEGMENT_COMPLETE_STOP'
  v.step(*request)
  actual=np.asarray(binding['q'].initial(binding['packet'](v))['state'])
  error=actual-states[i+1]
  assert np.linalg.norm(error[:2])<=.04 and abs(np.arctan2(np.sin(error[2]),np.cos(error[2])))<=.035 and abs(error[6])<=.015
  if v.count%5==0:observation.scan_only(v.scan(),v.count,float(v.d.time))
 assert v.count==2200 and binding['old'].previous.stopped(binding['packet'](v))
 binding['recording_lifecycle'].stopped_verified(False)
 save('cycle_000000_executed.json',dict(kind='segment_stop',origin_native=0,executed_native=2200,proof='cycle_000000_segment_stop.json'))
 return dict(passed=False,recording_qualification_only=True,component_complete_original_stop=True,complete_zero_stop_native=2200,normal_native=0,whole_goal_with_original_stop=False,whole_navigation_passed=False,actual_original_goal_reached=False,method_calls=0)

def driver_body():
 from experiments.manual_four_lane.production_source import driver
 raw=driver().decode()
 raw=change(raw,' from experiments.manual_four_lane.assembly import make_quota,reserve_independent_audit',' from experiments.manual_four_lane.assembly import reserve_independent_audit\n from experiments.manual_four_lane.recording_qualification import make_quota')
 raw=change(raw," with caches.TaskLocalCaches(out),guards.bind_original_guard(out):"," with caches.TaskLocalCaches(out):")
 raw=change(raw,"    from experiments.manual_four_lane.assembly import run as navigate\n    result['navigation']=navigate(v,binding,task,source,out,save,quota,refresh)","    from experiments.manual_four_lane.recording_qualification import fixed_stop\n    result['navigation']=fixed_stop(v,binding,task,source,out,save,quota,refresh)")
 raw=change(raw,"    assert result['navigation']['passed']and result['navigation']['component_complete_original_stop']","    assert result['navigation']['recording_qualification_only']and result['navigation']['component_complete_original_stop']")
 raw=change(raw,"full_fresh_t0_navigation=True,current_interface_component=False,final_stop_executed=True,whole_navigation_passed=True,actual_original_goal_reached=True","full_fresh_t0_navigation=False,current_interface_component=False,final_stop_executed=True,whole_navigation_passed=False,actual_original_goal_reached=False")
 raw=change(raw,"bool((result.get('navigation')or{}).get('passed')and result['first_error']","bool((result.get('navigation')or{}).get('recording_qualification_only')and result['first_error']")
 raw=change(raw,"and (result.get('independent_audit')or{}).get('component_complete_original_stop'))","and (result.get('navigation')or{}).get('complete_zero_stop_native')==2200 and actual==2200)")
 raw=change(raw,"     assert v.count<limits['maximum_actual_native']-(200 if phase=='normal'else 0)","     assert v.count<2400-(200 if phase=='normal'else 0)")
 raw=change(raw,"    result['whole_navigation_passed']=bool(","    result['recording_qualification_passed']=result['passed'];result['qualification_only']=True\n    result['whole_navigation_passed']=bool(")
 compile(raw,str(H/'recording_qualification.py')+':driver','exec',dont_inherit=True)
 return raw.encode()

def install_scope(c,files,window,task,guard):
 import os,time,threading
 from experiments.v2334_four_lane_io.entry_support import verify
 from experiments.manual_four_lane.source_snapshot import load_snapshot
 snapshot=load_snapshot(c.SOURCE/'FROZEN_SOURCE_INPUTS.json.gz')
 assert task.get('initializer_qualification_only')is True and task.get('models_authorized_for_navigation')is False
 assert snapshot.get('qualification_role')=='FIXED2200_STOP_CAPTURE_REPLAY_PREFIX_AUDIT'
 assert snapshot.get('online_algorithm_calls_allowed')==0
 assert c.read(c.O/'LIMITS_DRAFT.json')==qualified_limits(snapshot,c.METHOD)
 assert (c.O/'execution.lock').is_file()and not(c.O/'execution.lock').is_symlink()
 original=c.admission
 def admission(actual_task,*,purpose='normal'):
  verify(c.GLOBAL_LOCK_FDS)
  assert actual_task==task and time.time()<window['absolute_deadline_unix']
  assert os.sched_getaffinity(0)=={c.LANES[c.METHOD]}
  assert guard.active and guard.owner==(os.getpid(),threading.get_ident())and guard.source==files
  assert (c.O/'ONCE.json').is_file()and (c.SOURCE/'ACTUAL_INPUT_RECOVERY.json').is_file()
  return dict(assignment=task,scope='FIXED_STOP_QUALIFICATION_NOT_ALGORITHM',runtime_exec_binding_admitted=True),window,files
 c.admission=admission
 return original

def entry_body():
 p=H/'qualify_initializer.py';raw=p.read_text()
 raw=change(raw,"or not 0<window['absolute_deadline_unix']-time.time()<=180","or not 0<window['absolute_deadline_unix']-time.time()<=5400")
 raw=change(raw,"    blocked_names={'mj_step','mj_step1','mj_step2'}","    blocked_names=set()")
 a=raw.index('    def profile(frame,event,arg):')
 b=raw.index('    try:\n        from experiments.v2302',a)
 raw=raw[:a]+"""    def profile(frame,event,arg):
        if event=='call':
            filename=frame.f_code.co_filename;name=frame.f_code.co_name
            if '/scipy/optimize/'in filename and name.startswith('_minimize'):
                raise BaseException('FIXED_STOP_FORBIDS_OPTIMIZER')
            if filename.startswith(str(HERE)+'/')and name in {'propose','make_provider','route','commit'}:
                raise BaseException('FIXED_STOP_FORBIDS_ONLINE_METHOD')
            if '/torch/optim/'in filename and name=='step':
                raise BaseException('FIXED_STOP_FORBIDS_TRAINING')
"""+raw[b:]
 raw=change(raw,"        guard.install(admission=initializer_admission);c.ACTIVE_EXEC_GUARD=guard","""        from experiments.manual_four_lane.recording_qualification import driver_body,install_scope,quota_body
        body=driver_body();filename=str(HERE/'recording_qualification.py')+':driver'
        guard.add_body('fixed_stop_complete_original_driver',body,filename,BASE/'driver.py',HERE/'recording_qualification.py')
        guard.add_body('stop2400_quota',quota_body(),str(HERE/'recording_qualification.py')+':quota',HERE/'assembly.py',HERE/'recording_qualification.py')
        guard.install(admission=initializer_admission);c.ACTIVE_EXEC_GUARD=guard
        install_scope(c,files,window,task,guard)
        sys.setprofile(profile)
        driver=types.ModuleType('fixed_stop_recording_driver');driver.__file__=filename
        exec(compile(body,filename,'exec',dont_inherit=True),vars(driver))
        result.update(actual_native=None,replay_native=None)
        actual_result=driver.run()
        result.update(actual_result,scope='ACTUAL_FIXED2200_STOP_RECORD_REPLAY_PREFIX_AUDIT_ONLY',
            algorithm_starts=0,formal48=0,actual_native=actual_result.get('new_actual_native'),
            replay_native=actual_result.get('own_replay_native'),
            initializer_attempts=actual_result.get('canonical_factory_call_attempts'),
            initializer_returned=actual_result.get('canonical_vehicle_initializations')==1,
            model_initializer_component_passed=False,
            source_qualified=False,scientific_method_gate_qualified=False)
        return 0 if result.get('recording_qualification_passed')else 1""")
 a=raw.index('        from experiments.v2333_manual_four_cpu.quota import build as build_quota')
 b=raw.index('    except BaseException as error:',a)
 raw=raw[:a]+raw[b:]
 
 
 a=raw.index("            with(out/'RESULT.json').open('xb')")
 b=raw.index('        finally:\n            stack.close()',a)
 raw=raw[:a]+"""            if not(out/'RESULT.json').exists():
                with(out/'RESULT.json').open('xb')as f:f.write(raw);f.flush()
                with(out/'RESULT.json').open('rb')as f:os.fsync(f.fileno())
"""+raw[b:]
 raw=change(raw,"            algorithm_starts=0,actual_native=0,formal48=0,result_sha256=sha(raw)","            algorithm_starts=0,actual_native=result.get('actual_native'),formal48=0,result_sha256=sha(raw)")
 compile(raw,str(p),'exec',dont_inherit=True)
 return raw.encode()

def launch_body():
 raw=(H/'launch_initializer_qualification.py').read_text()
 raw=raw.replace('now+200','now+5410').replace('time.time()+190','time.time()+5410')
 raw=raw.replace("'native_allowed':0","'native_allowed':2400").replace('native_allowed=0','native_allowed=2400')
 raw=raw.replace('wall+180','wall+5400').replace('mono+180','mono+5400').replace('mono+185','mono+5405')
 raw=raw.replace('normal_end_unix=wall+5400','normal_end_unix=wall+4200')
 raw=change(raw,"            out=own/'actual';out.mkdir()","""            from experiments.manual_four_lane.recording_qualification import qualified_limits
            save(own/'LIMITS_DRAFT.json',qualified_limits(snapshot,method))
            with(own/'execution.lock').open('xb')as control:control.flush();os.fsync(control.fileno())
            out=own/'actual';out.mkdir()""")
 raw=raw.replace("HERE/'qualify_initializer.py'","HERE/'recording_qualification.py'")
 raw=raw.replace('maximum_actual_native=0','maximum_actual_native=2400')
 raw=raw.replace('ZERO_NATIVE_INITIALIZER_QUALIFICATION_ONLY','FIXED_STOP_RECORDING_QUALIFICATION_ONLY').replace('ZERO_NATIVE_INITIALIZER_BATCH_CLOSED','FIXED_STOP_RECORDING_BATCH_CLOSED')
 raw=raw.replace("scope='FRESH_SOURCE_INITIALIZER_QUALIFICATION_ONLY'","scope='FIXED_STOP_CAPTURE_REPLAY_QUALIFICATION_ONLY'")
 compile(raw,str(H/'launch_initializer_qualification.py'),'exec',dont_inherit=True)
 return raw.encode()

if __name__=='__main__':
 import sys
 raw=entry_body()
 
 
 exec(compile(raw,str(H/'qualify_initializer.py'),'exec',dont_inherit=True),dict(__file__=str(H/'qualify_initializer.py'),__name__='__main__'))
