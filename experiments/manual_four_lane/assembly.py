import os
from pathlib import Path
import sys
import threading
import types
from experiments.manual_four_lane import providers
from experiments.manual_four_lane.filter_client import ClientFactory,reserve_before_model
from experiments.manual_four_lane.sccr_source import bodies
from experiments.v2333_manual_four_cpu.budget import LANES
from experiments.v2334_four_lane_io.entry_support import verify
HERE=Path(__file__).resolve().parent
R=HERE.parents[1]
FILTER=R/'experiments/v2271_joined_initializer_recording_driver'
SCCR=R/'experiments/v2176_sccr_common_plant_component'
def require_owner(task,source,*,purpose='normal'):
 import context
 method=context.METHOD
 if method not in LANES or os.sched_getaffinity(0)!={LANES[method]}or Path(context.__file__).absolute()!=HERE/'context.py':
  raise ValueError('NEW_COMMON_OWNER_CONTEXT_CPU_REQUIRED')
 (checked,window,actual_source)=context.admission(task,purpose=purpose)
 if actual_source!=source or checked['assignment']!=task:
  raise ValueError('NEW_COMMON_ASSIGNMENT_OR_SOURCE_CHANGED')
 guard=context.ACTIVE_EXEC_GUARD
 if guard is None or not guard.active or guard.source!=source or(guard.owner!=(os.getpid(),threading.get_ident())):
  raise ValueError('NEW_COMMON_ACTIVE_SOURCE_GUARD_REQUIRED')
 verify(context.GLOBAL_LOCK_FDS)
 for p in(Path(__file__).absolute(),HERE/'providers.py',HERE/'navigation.py'):
  guard.pinned(p)
 return(context,guard)
def register_derived_bodies(guard,method):
 if guard.active or method not in LANES:
  raise ValueError('REGISTER_NEW_BODIES_BEFORE_GUARD_INSTALL')
 if method in('PSF','PCBF'):
  from experiments.manual_four_lane.client_source import body
  guard.add_body('manual_full_filter_client',body(),str(HERE/'client_source.py')+':client',FILTER/'native_client.py',HERE/'client_source.py')
 elif method=='SCCR':
  for(name,raw)in bodies().items():
   guard.add_body('manual_recurrent_'+name,raw,str(SCCR/name),SCCR/name,HERE/'sccr_source.py')
 if method in('PSF','PCBF','SCCR'):
  from experiments.manual_four_lane.auditor_source import all_bodies
  for(path,raw)in all_bodies(method).items():
   guard.add_body('manual_scientific_'+path.name,raw,str(path),path,HERE/'auditor_source.py')
def cold_reservations(method,quota):
 if method=='PRIEST':
  from experiments.manual_four_lane_batch.large_console import reserve
  reserve(quota)
 elif method in('PSF','PCBF'):
  reserve_before_model(quota)
 elif method not in LANES:
  raise ValueError('UNREGISTERED_METHOD')
 from experiments.manual_four_lane.owner_budget import KEY,OWNER_HOLD
 quota.hold(KEY,OWNER_HOLD)
def make_provider(v,binding,task,source,out,save,quota):
 (context,guard)=require_owner(task,source)
 (method,np)=(context.METHOD,binding['q'].np)
 shared=method in ('PSF','PCBF','PRIEST')
 if method=='PRIEST':
  from experiments.manual_dec01_remaining.priest_provider import Priest
  from experiments.manual_dec01_remaining.priest_transport import PriestClient, selected_port
  build=context.load('manual_fresh_priest_frame',FILTER/'current_request.py').build
  controller=Priest(task=task,source=source,np=np,save=save,build_request=build,
   client_factory=PriestClient(quota,out),port=selected_port(source),v=v,out=out)
 elif shared:
  for name in ('client_source.py','filter_client.py','peer.py','worker.py','channel.py'):guard.pinned(HERE/name)
  build=context.load('manual_fresh_filter_frame',FILTER/'current_request.py').build
  controller=providers.Filter(method=method,task=task,source=source,np=np,save=save,build_request=build,client_factory=ClientFactory(quota,out),v=v,out=out)
 else:controller=context.load('manual_persistent_sccr_controller',SCCR/'cp_controller.py').Controller(task['run_id'])
 guard.pinned(HERE/'sccr_source.py')
 source_bodies=bodies(method)
 modules={}
 def scoped_load(name,path):
  path=Path(path).absolute()
  if path.parent==SCCR and path.name in source_bodies:
   if path.name not in modules:
    raw=source_bodies[path.name];guard.pinned(path)
    module=types.ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    exec(compile(raw,str(path),'exec',dont_inherit=True),vars(module));module.load=scoped_load
    modules[path.name]=module
   return modules[path.name]
  return context.load(name,path)
 try:sampler=scoped_load('manual_recurrent_shared_sampler',SCCR/'union_sampler.py').Sampler(v,np,save,quota,source,out,task,binding,controller)
 except BaseException:
  controller.close();raise
 if shared:
  controller.sampler=sampler;controller.bind_shared_sensor(sampler.capture);return controller
 return providers.SCCR(task=task,controller=controller,sampler=sampler,save=save,np=np)
def run(v,binding,task,source,out,save,quota,refresh):
 require_owner(task,source)
 from experiments.manual_four_lane.navigation import run as navigate
 provider=make_provider(v,binding,task,source,out,save,quota)
 return navigate(v,binding,task,source,out,save,quota,refresh,provider=provider)
def require_driver_entry():
 import context
 return require_owner(context.read(context.O/'PILOT_TASK.json'),context.ACTIVE_EXEC_GUARD.source if context.ACTIVE_EXEC_GUARD else{})
def make_quota(output,limits,source):
 import context
 (context,guard)=require_owner(context.read(context.O/'PILOT_TASK.json'),source)
 from experiments.v2333_manual_four_cpu.quota import build
 from experiments.manual_four_lane.owner_budget import require_reservation
 import subprocess
 record=context.frozen(context.SOURCE/'GROUP_RESERVATION.json',source)
 authority=None
 if record.get('scope')=='FRESH_ACTUAL_REMAINING_ONE_LANE_RESERVATION':
  authority=context.frozen(context.SOURCE/'AUTHORIZATION.json',source)
 budget=require_reservation(record,remaining_authority=authority)
 if Path(output).absolute()!=context.O/'actual':
  raise ValueError('FOREIGN_LANE_QUOTA_OUTPUT')
 def allocated(path):
  return int(subprocess.check_output(['du','-sx','-B1',str(path)],text=True,timeout=20).split()[0])
 (parent,receipt)=build(context.METHOD,budget,output,measure_own=lambda _:allocated(context.O))
 base=parent.prepare_grant.__globals__['base']
 def measure(path,actual_limits):
  if Path(path).absolute()!=Path(output).absolute()or actual_limits!=limits:
   raise ValueError('QUOTA_OUTPUT_OR_LIMITS_CHANGED')
  own=allocated(context.O)
  budget.admit_lane(context.METHOD,own_allocated=own,pending_and_held=0)
  reservation=budget.report()
  return(own,max(budget.charged_before_group+reservation['total_task_reservation']-reservation['each_task_cap']+own,allocated(R/'runs')))
 base.measure=measure
 from experiments.v2302_integrated_psf_capability.capacity import NORMAL_POOL,RESERVED_KEYS
 from experiments.manual_four_lane.owner_budget import OWNER_HOLD
 from experiments.manual_four_lane_batch.production_capacity import selected as capacity_selected,bound
 normal_pool=NORMAL_POOL-OWNER_HOLD
 if capacity_selected(context):
  if context.METHOD in ('SCCR','PRIEST'):
   from experiments.manual_four_lane_batch.production_capacity import remaining_bound
   complete=remaining_bound(context.METHOD)
  else:complete=bound()
  normal_pool=complete['total_bytes']-complete['items']['physical_error_and_terminal_bytes']
 class Quota(parent):
  def __init__(self,*args,**kwargs):
   super().__init__(*args,**kwargs)
   if limits['maximum_actual_native']!=60000:
    raise ValueError('ORIGINAL60000_NATIVE_CEILING_REQUIRED')
   self.normal_debited=0
  def charge_write(self,path,size):
   reserved=bool(self.spending.intersection(RESERVED_KEYS))
   if not reserved and(size<0 or self.normal_debited+size>normal_pool):
    raise ValueError('ORIGINAL80MIB_OTHER_IO_POOL_EXHAUSTED')
   super().charge_write(path,size)
   if not reserved:
    self.normal_debited+=size
 if'quota'in sys.modules:
  raise ValueError('STALE_LEGACY_QUOTA_ALIAS')
 alias=types.ModuleType('quota')
 alias.__file__=str(Path(__file__).absolute())
 (alias.base,alias.EvidenceQuota)=(base,Quota)
 sys.modules['quota']=alias
 return Quota(output,limits)
def reserve_independent_audit(quota):
 require_driver_entry()
 from experiments.v2279_joined_independent_auditor_binding.joined import reserve_cold
 reserve_cold(quota)
def physical_binding(output):
 require_driver_entry()
 import context
 binding=context.load('manual_original_physical_binding',FILTER/'physical_binding.py')
 return binding.physical_binding(output)
def independent_audit(task,result,source,*,predictive_arrays,quota,save_byte_proof):
 (context,guard)=require_owner(task,source,purpose='independent_audit')
 module=context.load('manual_original_byte_and_scientific_auditor',R/'experiments/v2279_joined_independent_auditor_binding/joined.py')
 return module.audit(task,result,source,predictive_arrays=predictive_arrays,quota=quota,save_byte_proof=save_byte_proof,global_lock_fds=context.GLOBAL_LOCK_FDS)

def shared_frame(frame, receipt, record, np, source):
 """Deliver a real producer's full observation; never synthesize sensor data."""
 import copy, hashlib, json
 from experiments.manual_four_lane.method_artifacts import verify_shared_frame, SHARED_PRODUCERS
 digest = lambda x: hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
 c = frame['current']; r = frame['request']; p = receipt['packet']
 if c['receipt_sha256'] != digest(receipt): raise ValueError('SHARED_SENSOR_FILTER_RECEIPT_BINDING')
 for value,key in ((c,'input_sha256'),(r,'request_sha256')):
  clean = dict(value); h = clean.pop(key)
  if digest(clean) != h: raise ValueError('ORIGINAL_FILTER_FRAME_DIGEST')
 sensor = record['sensor_packet']; proof = sensor['producer_proof']; k = p['native_tick']
 if record['receipt'] != receipt or digest(sensor) != record['sensor_packet_sha256']:
  raise ValueError('SHARED_SENSOR_RECEIPT_OR_PACKET')
 if (sensor['native'] != k or sensor['sim_time'] != p['sim_time'] or sensor['body'] != p['body']
     or c['native'] != r['origin_native'] or c['native'] != k or c['sim_time'] != p['sim_time']
     or c['pose'] != p['body'][:3] or c['run_id'] != r['run_id'] or c['run_id'] != proof['episode_id']
     or c['method'] != r['method'] or c['method'] not in ('PSF','PCBF','PRIEST')
     or not record['actual_state_qpos_qvel_ctrl_mocap_time_byte_exact']
     or not proof['actual_fresh_sensor'] or not proof['no_hidden_actor_truth'] or proof['native'] != k):
  raise ValueError('SHARED_SENSOR_FRESH_EPISODE_MEASURED_ORIGIN')
 counts = record['model_counts']
 if counts['inflight'] is not None or counts['forward_attempts'] != counts['forward_returns']:
  raise ValueError('SHARED_SENSOR_INCOMPLETE_PRODUCER')
 values = np.asarray(record['observation186'],dtype='<f4')
 if values.shape != (186,) or not np.isfinite(values).all(): raise ValueError('COMPLETE186_FINITE_FLOAT32')
 public = dict(schema='SOURCE_BOUND_COMPLETE186_FILTER_DELIVERY_V1',native_tick=k,sim_time=p['sim_time'],
  episode_id=proof['episode_id'],origin_packet_sha256=receipt['packet_sha256'],
  sensor_packet_sha256=record['sensor_packet_sha256'],producer_sources={n:source[n]for n in SHARED_PRODUCERS},
  complete186_f32_le_hex=values.tobytes().hex(),
  measured_packet=copy.deepcopy(p),causal_scan=copy.deepcopy(receipt['scan']),
  public_body_path=copy.deepcopy(sensor['path_world']),whole_goal_xy=copy.deepcopy(sensor['goal_xy']),physical_authority=False)
 result = copy.deepcopy(frame); c = result['current']; r = result['request']
 c.pop('input_sha256'); c['shared_information'] = public; c['input_sha256'] = digest(c)
 r.pop('request_sha256'); r['input_sha256'] = c['input_sha256']
 r['shared_information_sha256'] = digest(public); r['request_sha256'] = digest(r)
 verify_shared_frame(result, source)
 return result
