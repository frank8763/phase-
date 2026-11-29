import hashlib,importlib.util,json,os,sys,time,types
from pathlib import Path
R=Path(os.environ['PHASE_REPO']).resolve(); OLD=R/'experiments/v2151_psf_wrapper_identity_binding'; N=R/'runs/v2288_psf_runtime_repair'; O=N/'components/PSF'; IN=N/'inputs'
REVIEW='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'; M=R/'runs/v2151_psf_wrapper_identity_binding/components/PSF'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def put(p,x):p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False,default=lambda a:a.tolist()).encode()+b'\n')
def mod(name,path):s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);sys.modules[name]=m;s.loader.exec_module(m);return m
def main():
 assert os.sched_getaffinity(0)=={2} and sha(R/'REVIEW_PENDING')==REVIEW and not O.exists();O.mkdir(parents=True);(O/'actual').mkdir();IN.mkdir(parents=True,exist_ok=True)
 for n in ('v2274_certificate','v2274_eligibility','v2283_certificate','v2283_eligibility'):assert (IN/n).is_file()
 for n in ('SOURCE_FREEZE.json','SOURCE_QUALIFICATION.json','POST_SOURCE_STORAGE_BARRIER.json','CURRENT_SOURCE_REMOTE_RECOVERY.json','BASELINE_DRAFT.json'): (N/n).write_bytes((R/'runs/v2151_psf_wrapper_identity_binding'/n).read_bytes());(O/'LIMITS_DRAFT.json').write_bytes((M/'LIMITS_DRAFT.json').read_bytes())
 task=json.loads((M/'PILOT_TASK.json').read_text());task.update(output=str(O/'actual'),run_id='v2288_psf_runtime_repair_psf');put(O/'PILOT_TASK.json',task)
 now=time.time();boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip();w=dict(started_unix=now,started_monotonic=time.monotonic(),absolute_deadline_unix=now+5400,hard_stop_monotonic=time.monotonic()+5400,normal_end_unix=now+4200,boot_id=boot);put(O/'PILOT_WINDOW.json',w);put(O/'PILOT_ONCE_CLAIM.json',dict(owner_pid=os.getpid(),unix=now,maximum_factory_attempts=1,model_initializations_so_far=0,CPU=2,component_only=True,formal_tasks=0));a=json.loads((M/'PILOT_ADMISSION.json').read_text());a.update(assignment=task,source_freeze_sha256=sha(N/'SOURCE_FREEZE.json'));put(O/'PILOT_ADMISSION.json',a); 
 ctx=mod('context',OLD/'context.py');ctx.SOURCE=N;ctx.O=O;sys.path[:0]=[str(R),str(OLD)];
 cert=(IN/'v2283_certificate').read_bytes();elig=(IN/'v2283_eligibility').read_bytes();prior_cert=(IN/'v2274_certificate').read_bytes();prior_elig=(IN/'v2274_eligibility').read_bytes();mc=mod('v2285_credit',R/'experiments/v2285_measured_quota_credit/census.py');cls,census=mc.bind(O/'actual',certificate_raw=cert,eligibility_raw=elig,prior_certificate_raw=prior_cert,prior_eligibility_raw=prior_elig);qmod=types.ModuleType('quota');qmod.EvidenceQuota=cls;qmod.base=cls.prepare_grant.__globals__['base'];sys.modules['quota']=qmod
 muj=Path('/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/site-packages/mujoco');assert muj.is_dir();
 for so in sorted((muj/'plugin').glob('*.so')):assert 'not found' not in __import__('subprocess').run(['ldd',str(so)],env=dict(os.environ,LD_LIBRARY_PATH=str(muj)),capture_output=True,text=True,check=True).stdout
 os.environ['LD_LIBRARY_PATH']=str(muj)+':'+os.environ.get('LD_LIBRARY_PATH','');mod('cpu_policy',OLD/'cpu_policy.py').install();(O/'execution.lock').touch();drv=mod('v2288_driver',OLD/'driver.py');result=drv.run();put(O/'COMPLETION.json',dict(closed=True,passed=bool(result.get('passed')),formal_tasks=0,source='V2288_RUNTIME_BINDING',actual_native=result.get('new_actual_native'),own_replay_native=result.get('own_replay_native'),whole_navigation_passed=result.get('whole_navigation_passed'),first_error=result.get('first_error'),loader_path=str(muj),quota_upper=census.new_upper));return 0 if result.get('passed') else 1
if __name__=='__main__':raise SystemExit(main())
