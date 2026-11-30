"""One source-recovered PSF mathematical query from a real live186 record.

This is a solver/runtime qualification. It grants no original-vehicle gate,
formal task, physical action, or repeated query.
"""
import argparse,hashlib,importlib.util,json,os,signal,sys,time
from pathlib import Path
R=Path(__file__).resolve().parents[2]
H=Path(__file__).resolve().parent
C=R/'experiments/v2271_joined_initializer_recording_driver'
sha=lambda b:hashlib.sha256(b).hexdigest()
def main(root):
 from experiments.v2333_manual_four_cpu.resource_policy import install,report
 install('PSF')
 from experiments.manual_four_lane.native_affinity import install as seal
 seal()
 from experiments.v2334_four_lane_io.entry_support import receive,verify
 fds,ack=receive('PSF')
 from experiments.manual_four_lane.source_snapshot import load_snapshot
 s=load_snapshot(root/'FROZEN_SOURCE_INPUTS.json.gz');files=s['files']
 recovery=json.loads((root/'ACTUAL_INPUT_RECOVERY.json').read_bytes())
 if (s['qualification_role']!='REAL_LIVE186_ONE_PSF_NLP_ONLY'
     or s['maximum_solver_queries']!=1 or not recovery['every_actual_remote_block_member_whole_index_SHA']
     or recovery['snapshot_sha256']!=sha((root/'FROZEN_SOURCE_INPUTS.json.gz').read_bytes())):
  raise ValueError('REAL_RECOVERED_MATH_SOURCE_REQUIRED')
 for n,h in files.items():
  if sha((R/n).read_bytes())!=h:raise ValueError('MATH_SOURCE_CHANGED:'+n)
 own=root/'qualification/PSF';out=own/'actual';window=json.loads((own/'WINDOW.json').read_bytes())
 if not(own/'ONCE.json').is_file()or window['boot_id']!=Path('/proc/sys/kernel/random/boot_id').read_text().strip():
  raise ValueError('FRESH_MATH_ONCE_BOOT')
 def alarm(*_):raise TimeoutError('ORIGINAL_MATH180S')
 signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,max(.01,window['absolute_deadline_unix']-time.time()))
 sys.path[:0]=[str(H),str(C),str(R)]
 os.environ.update(PHASE_FILTER_METHOD='PSF',PHASE_TASK_ID='common_01')
 spec=importlib.util.spec_from_file_location('context',H/'context.py');context=importlib.util.module_from_spec(spec);sys.modules['context']=context;spec.loader.exec_module(context)
 context.SOURCE=root;context.O=own;context.GLOBAL_LOCK_FDS=fds
 def safe(path):
  p=Path(path).absolute()
  if not p.is_relative_to(R)or '..'in p.parts:raise ValueError('CANONICAL_MATH_INPUT')
  for q in (p,*p.parents):
   if q==R.parent:break
   if q.is_symlink():
    row=s['aliases'][str(q.relative_to(R))]
    if os.readlink(q)!=row['link']or q.resolve()!=R/row['target']or sha(q.resolve().read_bytes())!=row['sha256']:raise ValueError('MATH_ALIAS')
  return p
 context.safe_path=safe
 from experiments.v2302_integrated_psf_capability.guard import check_external
 check_external(context,files)
 result=dict(scope='ONE_PSF_REAL_LIVE186_MATHEMATICAL_QUERY_ONLY',passed=False,models=0,physical_native=0,replay_native=0,formal48=0,solver_queries=0,NLP_returns=0,internal_optimizer_work=None,all_six_original_vehicle_gates_still_required=True,actual_source_recovery=recovery,namespace_identity=ack)
 charged=0
 def save(name,value):
  nonlocal charged
  b=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode();charged+=len(b)
  if charged>1048576:raise ValueError('MATH_COMPLETE_OUTPUT1MIB')
  with(out/name).open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 try:
  sys.path.insert(0,str(R/'runs/v1491_priest_dependency_target/site'))
  import numpy as np
  from scipy.optimize import minimize
  src=R/s['real_sensor_output']
  record=context.read(src/'SCCR_UNION_000000.json');receipt=record['receipt']
  route=context.read(src/'SCCR_UNION_PUBLIC_ROUTE.json')
  before=sys.path[:];sys.path.insert(0,str(R/'experiments/v1370_overnight_controller_matrix'))
  try:segments=context.load('one_math_shared_segments',R/'experiments/v1370_overnight_controller_matrix/segments.py').split(np.asarray(route['original_virtual_rear_path']))
  finally:sys.path[:]=before
  nominal=context.load('one_math_nominal',C/'nominal.py');selected=nominal.reanchor(receipt['packet'],segments[0])
  frame=context.load('one_math_current_frame',C/'current_request.py').build(np,receipt,None,selected,files,run_id=record['sensor_packet']['producer_proof']['episode_id'],causal=None)
  from experiments.manual_four_lane.providers import shared_frame
  from experiments.manual_four_lane.method_artifacts import verify_shared_frame
  frame=shared_frame(frame,receipt,record,np,files);verify_shared_frame(frame,files);save('ACTUAL_FILTER_INPUT.json',frame)
  returns=[]
  def observe(row):
   if len(returns)>=1:raise ValueError('ONE_PSF_NLP_RETURN')
   returns.append(row);save('NLP_RAW_RETURN.json',row)
  from importlib.abc import MetaPathFinder
  class Ban(MetaPathFinder):
   def find_spec(self,n,*args):
    if n.split('.')[0]in {'mujoco','torch','jax','kernel','factory','vehicle','fast_predict','OpenGL'}:
     raise ValueError('MATH_NO_PLANT_POLICY:'+n)
  ban=Ban();sys.meta_path.insert(0,ban)
  verify(fds);result['solver_queries']=1;save('SOLVER_ATTEMPT.json',dict(queries=1,inflight=True,original_deadline=window['absolute_deadline_unix']))
  scope=context.load('one_math_source_dependencies',C/'filter_scope.py').scope
  with scope(files)as m:
   answer=m.filter.solve(np,minimize,frame['request']['case'],frame['request']['public_known'],'PSF',observe)
   if returns:
    q=returns[0];values,_,_=m.filter.values_jac(q['x'],frame['request']['case'],frame['request']['public_known'],'PSF')
    residual=max(values)
    if abs(residual-q['maximum_constraint_residual'])>1e-8:raise ValueError('INDEPENDENT_RETURN_RESIDUAL')
    poses,_=m.filter.rollout_jac(q['x'],frame['request']['case']['pose'],frame['request']['case']['gear'])
    clearance=min(min(m.oracle.distances(p,frame['request']['public_known']))for p in poses)
    result.update(independent_maximum_residual=float(residual),independent_minimum_sampled_clearance=float(clearance))
   else:result['initial_refusal_before_NLP']=answer.get('expected_refusal')
  result.update(numerical=answer,NLP_returns=len(returns),passed=bool(answer.get('passed')and answer.get('original_hard_geometry_passed')and answer.get('maximum_slack',float('inf'))<=1e-7),actual_live186_input_bytes=744,online_original_vehicle_algorithm=False,raw_source_eligibility_only=True)
 except BaseException as e:
  import traceback
  result.update(first_error=repr(e),traceback=traceback.format_exc())
 finally:
  signal.setitimer(signal.ITIMER_REAL,0)
  result.update(all_source_SHA_after=all(sha((R/n).read_bytes())==h for n,h in files.items()),actual_resource_report=report(),closed=True)
  if not result['all_source_SHA_after']:result['passed']=False
  save('RESULT.json',result)
  for fd in fds:os.close(fd)
 print(json.dumps(dict(scope=result['scope'],passed=result['passed'],solver_queries=result['solver_queries'],NLP_returns=result['NLP_returns'],first_error=result.get('first_error'),models=0,physical_native=0,formal48=0)),flush=True)
 return 0 if result['passed']else 1
if __name__=='__main__':
 sys.path.insert(0,str(R));p=argparse.ArgumentParser();p.add_argument('--method',choices=['PSF'],required=True);p.add_argument('--source-root',type=Path,required=True);a=p.parse_args()
 raise SystemExit(main(a.source_root.absolute()))
