from pathlib import Path as D
import ast as E
R=D(__file__).resolve().parents[2]
H=D(__file__).resolve().parent
B=R/'experiments/v2271_joined_initializer_recording_driver'
def change(raw,old,new):
 if raw.count(old)!=1:
  raise ValueError('FIXED_STOP_EXACT_SEAM:'+old[:80])
 return raw.replace(old,new,1)
def qualified_limits(s,m):
 import json as F,hashlib as G
 p=R/s['qualification_limits_paths'][m]
 b=p.read_bytes()
 assert G.sha256(b).hexdigest()==s['files'][str(p.relative_to(R))]
 v=F.loads(b)
 assert v['maximum_actual_native']==v['maximum_replay_native']==0
 v.update(maximum_actual_native=2400,maximum_replay_native=2400)
 if s.get('complete_record_capacity') is True:
  from experiments.manual_four_lane_batch.production_capacity import task_limit,GLOBAL_BYTES
  v.update(maximum_task_evidence_bytes=task_limit(m),storage_limit_bytes=GLOBAL_BYTES)
 return v
def quota_body():
 p=H/'assembly.py'
 t=E.parse(p.read_bytes())
 z=[]
 for n in E.walk(t):
  if isinstance(n,E.Compare)and len(n.comparators)==1 and isinstance(n.left,E.Subscript)and isinstance(n.left.slice,E.Constant)and(n.left.slice.value=='maximum_actual_native')and isinstance(n.comparators[0],E.Constant)and(n.comparators[0].value==60000):
   z.append(n)
 assert len(z)==1
 z[0].comparators[0].value=2400
 return(E.unparse(t)+'\n').encode()
def make_quota(*a):
 import sys as I,types as J
 n='_stop_quota'
 if n not in I.modules:
  m=J.ModuleType(n)
  m.__file__=str(H/'assembly.py')
  I.modules[n]=m
  exec(compile(quota_body(),str(H/'recording_qualification.py')+':quota','exec',dont_inherit=True),vars(m))
 return I.modules[n].make_quota(*a)
def fixed_stop(v,binding,task,source,out,save,quota,refresh):
 from context import load as K,read as L,C,digest as M
 np=binding['q'].np
 import context as N,sys as I
 from experiments.manual_four_lane.lifecycle import validate as O
 O(np,I.modules['mujoco'],N.ACTIVE_EXEC_GUARD)
 d=K('stop_qualification_observation',C/'observation.py')
 h=K('stop_qualification_response',C/'response.py')
 y=L(out/'physics/SETUP.json')
 A=d.scan_only(v.scan(),v.count,float(v.d.time))
 k=d.acquire(v,binding,A)
 r=k['packet']
 assert v.count==0 and(not r['dynamic_discovered'])
 save('cycle_000000_origin.json',dict(origin_native=0,receipt=k))
 from experiments.manual_four_lane.launch_packed_psf90 import UNIFIED_SOURCE,WIRE_SOURCE
 if N.SOURCE in (UNIFIED_SOURCE,WIRE_SOURCE) or N.CAPTURE_LAYOUT=='PHREC1_BATCH':
  from experiments.manual_four_lane.preflight_four import capture_live
  # Reuse this exact native-zero receipt rather than emit another scan.
  sensor=capture_live(N,N.ACTIVE_EXEC_GUARD,v,np,task,source,quota,out,N.read(N.O/'WINDOW.json'),binding,
                      receipt=k,save_request=N.METHOD in {'PSF','PCBF','PRIEST'},owner_save=save)
  save('UNIFIED_LIVE_INPUT_QUALIFICATION.json',sensor)
 g=[[0.0,0.0,False]for _ in range(2200)]
 prove=getattr(binding['predictive_arrays'],'prove',h.prove)
 (x,u,e,q)=prove(binding['q'],y,r,g,np.asarray(task['goal_xy']),None)
 x.update(origin_packet_sha256=M(r),receipt=k,executed_native=0,arrays='cycle_000000_segment_stop.npz')
 x['hybrid_evidence']=binding['predictive_arrays'].persist(x,dict(states=u,controls=e,memory=q,requests=np.asarray(g,float)))
 save('cycle_000000_segment_stop.json',x)
 assert x['passed'],'FIXED_ZERO_STOP_ORIGINAL_FULL_PROOF_REFUSED'
 for(i,l)in enumerate(g):
  v.adapter.parked_target=None
  v._chain_phase='FILTER_SEGMENT_COMPLETE_STOP'
  v.step(*l)
  o=np.asarray(binding['q'].initial(binding['packet'](v))['state'])
  w=o-u[i+1]
  assert np.linalg.norm(w[:2])<=0.04 and abs(np.arctan2(np.sin(w[2]),np.cos(w[2])))<=0.035 and(abs(w[6])<=0.015)
  if v.count%5==0:
   d.scan_only(v.scan(),v.count,float(v.d.time))
 assert v.count==2200 and binding['old'].previous.stopped(binding['packet'](v))
 binding['recording_lifecycle'].stopped_verified(False)
 save('cycle_000000_executed.json',dict(kind='segment_stop',origin_native=0,executed_native=2200,proof='cycle_000000_segment_stop.json'))
 return dict(passed=False,recording_qualification_only=True,component_complete_original_stop=True,complete_zero_stop_native=2200,normal_native=0,whole_goal_with_original_stop=False,whole_navigation_passed=False,actual_original_goal_reached=False,method_calls=0)
def driver_body(method=None,layout='legacy',native_prediction=False):
 from experiments.manual_four_lane.production_source import driver as P
 if layout=='PHREC1_BATCH':
  from experiments.manual_four_lane_batch.source import bodies
  raw=bodies(method,native_prediction)[B/'driver.py'].decode()
 elif layout=='PHREC1':
  from experiments.manual_four_lane.packed_driver_source import bodies
  raw=bodies(method)[B/'driver.py'].decode()
 elif layout=='legacy':raw=P().decode()
 else:raise ValueError('FIXED_STOP_UNKNOWN_CAPTURE_LAYOUT')
 raw=change(raw,' from experiments.manual_four_lane.assembly import make_quota,reserve_independent_audit',' from experiments.manual_four_lane.assembly import reserve_independent_audit\n from experiments.manual_four_lane.recording_qualification import make_quota')
 raw=change(raw,"    from experiments.manual_four_lane.assembly import run as navigate\n    result['navigation']=navigate(v,binding,task,source,out,save,quota,refresh)","    from experiments.manual_four_lane.recording_qualification import fixed_stop\n    result['navigation']=fixed_stop(v,binding,task,source,out,save,quota,refresh)")
 raw=change(raw,"    assert result['navigation']['passed']and result['navigation']['component_complete_original_stop']","    assert result['navigation']['recording_qualification_only']and result['navigation']['component_complete_original_stop']")
 raw=change(raw,"full_fresh_t0_navigation=True,current_interface_component=False,final_stop_executed=True,whole_navigation_passed=result['navigation']['whole_goal_with_original_stop'],actual_original_goal_reached=result['navigation']['actual_original_goal_reached']",'full_fresh_t0_navigation=False,current_interface_component=False,final_stop_executed=True,whole_navigation_passed=False,actual_original_goal_reached=False')
 raw=change(raw,"bool((result.get('navigation')or{}).get('passed')and result['first_error']","bool((result.get('navigation')or{}).get('recording_qualification_only')and result['first_error']")
 raw=change(raw,"and (result.get('independent_audit')or{}).get('component_complete_original_stop'))","and (result.get('navigation')or{}).get('complete_zero_stop_native')==2200 and actual==2200)")
 raw=change(raw,"     assert v.count<limits['maximum_actual_native']-(200 if phase=='normal'else 0)","     assert v.count<2400-(200 if phase=='normal'else 0)")
 raw=change(raw,"    result['whole_navigation_passed']=bool(","    result['recording_qualification_passed']=result['passed'];result['qualification_only']=True\n    result['whole_navigation_passed']=bool(")
 raw=change(raw,'and not inside and len(v.rows)==actual and remaining(window)>800:','and not inside and actual>0 and len(v.rows)==actual and remaining(window)>800:')
 compile(raw,str(B/'driver.py'),'exec',dont_inherit=True)
 return raw.encode()
def install_scope(c,files,window,task,guard):
 import os as Q,time as S,threading as T
 from experiments.v2334_four_lane_io.entry_support import verify as U
 from experiments.manual_four_lane.source_snapshot import load_snapshot as V
 j=V(c.SOURCE/'FROZEN_SOURCE_INPUTS.json.gz')
 assert task.get('initializer_qualification_only')is True and task.get('models_authorized_for_navigation')is False
 role='FIXED2200_PACKED_CAPTURE_REPLAY_PREFIX_AUDIT'if c.CAPTURE_LAYOUT in {'PHREC1','PHREC1_BATCH'}else'FIXED2200_STOP_CAPTURE_REPLAY_PREFIX_AUDIT'
 assert j.get('qualification_role')==role
 assert j.get('online_algorithm_calls_allowed')==0
 assert c.read(c.O/'LIMITS_DRAFT.json')==qualified_limits(j,c.METHOD)
 assert(c.O/'execution.lock').is_file()and(not(c.O/'execution.lock').is_symlink())
 f=c.admission
 def admission(actual_task,*,purpose='normal'):
  U(c.GLOBAL_LOCK_FDS)
  assert actual_task==task and S.time()<window['absolute_deadline_unix']
  assert Q.sched_getaffinity(0)=={c.LANES[c.METHOD]}
  assert guard.active and guard.owner==(Q.getpid(),T.get_ident())and(guard.source==files)
  assert(c.O/'ONCE.json').is_file()and(c.SOURCE/'ACTUAL_INPUT_RECOVERY.json').is_file()
  return(dict(assignment=task,scope='FIXED_STOP_QUALIFICATION_NOT_ALGORITHM',runtime_exec_binding_admitted=True),window,files)
 c.admission=admission
 return f
def entry_body():
 p=H/'qualify_initializer.py'
 raw=p.read_text()
 raw=change(raw,"LANES={'PSF':0,'PCBF':1,'SCCR':2}","LANES={'PSF':0,'PCBF':1,'SCCR':2,'PRIEST':3}")
 raw=change(raw,"    c.SOURCE=ROOT;c.O=ROOT/'qualification'/method",
            "    if snapshot.get('capture_layout')in {'PHREC1','PHREC1_BATCH'}:\n"
            "        from experiments.manual_four_lane.native_affinity import install as seal_affinity\n"
            "        seal_affinity()\n"
            "    c.SOURCE=ROOT;c.O=ROOT/'qualification'/method")
 raw=change(raw,"or not 0<window['absolute_deadline_unix']-time.time()<=180","or not 0<window['absolute_deadline_unix']-time.time()<=5400")
 raw=change(raw,"    blocked_names={'mj_step','mj_step1','mj_step2'}",'    blocked_names=set()')
 a=raw.index('    def profile(frame,event,arg):')
 b=raw.index('    try:\n        from experiments.v2302',a)
 raw=raw[:a]+"    def profile(frame,event,arg):\n        if event=='call':\n            filename=frame.f_code.co_filename;name=frame.f_code.co_name\n            if '/scipy/optimize/'in filename and name.startswith('_minimize'):\n                raise BaseException('FIXED_STOP_FORBIDS_OPTIMIZER')\n            if filename.startswith(str(HERE)+'/')and name in {'propose','make_provider','route','commit'}:\n                raise BaseException('FIXED_STOP_FORBIDS_ONLINE_METHOD')\n            if '/torch/optim/'in filename and name=='step':\n                raise BaseException('FIXED_STOP_FORBIDS_TRAINING')\n"+raw[b:]
 raw=change(raw,"and name in {'propose','make_provider','route','commit'}:",
            "and name in {'propose','make_provider','route','commit'} and not (name=='commit' and filename==str(HERE/'compact_applied_journal.py')):")
 raw=change(raw,'        guard=build(c,files)',
            "        c.CAPTURE_LAYOUT=snapshot.get('capture_layout','legacy')\n"
            "        if c.CAPTURE_LAYOUT in {'PHREC1','PHREC1_BATCH'} and snapshot.get('qualification_role')!='FIXED2200_PACKED_CAPTURE_REPLAY_PREFIX_AUDIT':\n"
            "            raise ValueError('PACKED_CAPTURE_REQUIRES_NEW_FIXED_STOP_SCOPE')\n"
            '        guard=build(c,files)')
 raw=change(raw,'        guard.install(admission=initializer_admission);c.ACTIVE_EXEC_GUARD=guard',"        from experiments.manual_four_lane.recording_qualification import driver_body,install_scope,quota_body\n        body=driver_body();filename=str(BASE/'driver.py')\n        guard.add_body('fixed_stop_complete_original_driver',body,filename,BASE/'driver.py',HERE/'recording_qualification.py')\n        guard.add_body('stop2400_quota',quota_body(),str(HERE/'recording_qualification.py')+':quota',HERE/'assembly.py',HERE/'recording_qualification.py')\n        from experiments.manual_four_lane.production_source import install_timer\n        install_timer(c,guard,method)\n        guard.install(admission=initializer_admission);c.ACTIVE_EXEC_GUARD=guard\n        install_scope(c,files,window,task,guard)\n        sys.setprofile(profile)\n        driver=types.ModuleType('fixed_stop_recording_driver');driver.__file__=filename\n        exec(compile(body,filename,'exec',dont_inherit=True),vars(driver))\n        result.update(actual_native=None,replay_native=None)\n        actual_result=driver.run()\n        result.update(actual_result,scope='ACTUAL_FIXED2200_STOP_RECORD_REPLAY_PREFIX_AUDIT_ONLY',\n            algorithm_starts=0,formal48=0,actual_native=actual_result.get('new_actual_native'),\n            replay_native=actual_result.get('own_replay_native'),\n            initializer_attempts=actual_result.get('canonical_factory_call_attempts'),\n            initializer_returned=actual_result.get('canonical_vehicle_initializations')==1,\n            model_initializer_component_passed=False,\n            source_qualified=False,scientific_method_gate_qualified=False)\n        return 0 if result.get('recording_qualification_passed')else 1")
 raw=change(raw,'body=driver_body();filename=',"body=driver_body(method,c.CAPTURE_LAYOUT,c.native_prediction_selected());filename=")
 raw=change(raw,'        result.update(actual_native=None,replay_native=None)\n',
            '        result.update(actual_native=None,replay_native=None,initializer_attempts=None,initializer_returned=None)\n')
 a=raw.index('        from experiments.v2333_manual_four_cpu.quota import build as build_quota')
 b=raw.index('    except BaseException as error:',a)
 raw=raw[:a]+raw[b:]
 a=raw.index("            with(out/'RESULT.json').open('xb')")
 b=raw.index('        finally:\n            stack.close()',a)
 raw=raw[:a]+"            if not(out/'RESULT.json').exists():\n                with(out/'RESULT.json').open('xb')as f:f.write(raw);f.flush()\n                with(out/'RESULT.json').open('rb')as f:os.fsync(f.fileno())\n"+raw[b:]
 raw=change(raw,'            algorithm_starts=0,actual_native=0,formal48=0,result_sha256=sha(raw)',"            algorithm_starts=0,actual_native=result.get('actual_native'),formal48=0,result_sha256=sha(raw)")
 compile(raw,str(p),'exec',dont_inherit=True)
 return raw.encode()
def launch_body():
 raw=(H/'launch_initializer_qualification.py').read_text()
 raw=raw.replace('now+200','now+5410').replace('time.time()+190','time.time()+5410')
 raw=raw.replace("'native_allowed':0","'native_allowed':2400").replace('native_allowed=0','native_allowed=2400')
 raw=raw.replace('wall+180','wall+5400').replace('mono+180','mono+5400').replace('mono+185','mono+5405')
 raw=raw.replace('normal_end_unix=wall+5400','normal_end_unix=wall+4200')
 raw=change(raw,"   out=own/'actual'\n   out.mkdir()","   from experiments.manual_four_lane.recording_qualification import qualified_limits\n   save(own/'LIMITS_DRAFT.json',qualified_limits(snapshot,method))\n   with(own/'execution.lock').open('xb')as control:control.flush();os.fsync(control.fileno())\n   out=own/'actual'\n   out.mkdir()")
 raw=raw.replace("HERE/'qualify_initializer.py'","HERE/'recording_qualification.py'")
 raw=raw.replace('maximum_actual_native=0','maximum_actual_native=2400')
 raw=raw.replace('ZERO_NATIVE_INITIALIZER_QUALIFICATION_ONLY','FIXED_STOP_RECORDING_QUALIFICATION_ONLY').replace('ZERO_NATIVE_INITIALIZER_BATCH_CLOSED','FIXED_STOP_RECORDING_BATCH_CLOSED')
 raw=raw.replace("scope='FRESH_SOURCE_INITIALIZER_QUALIFICATION_ONLY'","scope='FIXED_STOP_CAPTURE_REPLAY_QUALIFICATION_ONLY'")
 compile(raw,str(H/'launch_initializer_qualification.py'),'exec',dont_inherit=True)
 return raw.encode()
if __name__=='__main__':
 import sys as I
 raw=entry_body()
 exec(compile(raw,str(H/'qualify_initializer.py'),'exec',dont_inherit=True),dict(__file__=str(H/'qualify_initializer.py'),__name__='__main__'))
