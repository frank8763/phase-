import ast,hashlib,importlib.util,json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
FILES=[R/p for p in('experiments/v2282_sparse_execution_binding/driver.py','experiments/v2282_sparse_execution_binding/assembly.py','experiments/v2271_joined_initializer_recording_driver/context.py','experiments/v2271_joined_initializer_recording_driver/runtime_binding.py','experiments/v2271_joined_initializer_recording_driver/physical_binding.py','experiments/v2280_full_initializer_guard_lifetime/factory.py','experiments/v2280_full_initializer_guard_lifetime/scene_binding.py','experiments/v2280_full_initializer_guard_lifetime/arena.py','experiments/v2271_joined_initializer_recording_driver/navigation.py','experiments/v2271_joined_initializer_recording_driver/audit_component.py')]
STDLIB=set(getattr(sys,'stdlib_module_names',()))|{'__future__'}
sha=lambda b:hashlib.sha256(b).hexdigest()
def imports(p):
 n=set()
 for x in ast.walk(ast.parse(p.read_bytes(),str(p))):
  if isinstance(x,ast.Import):n|={a.name.split('.')[0]for a in x.names}
  elif isinstance(x,ast.ImportFrom)and x.module and x.level==0:n.add(x.module.split('.')[0])
 return n
def origin(n):
 s=importlib.util.find_spec(n);return None if s is None else s.origin
def ldd(p):
 q=subprocess.run(['ldd',str(p)],capture_output=True,text=True,timeout=12);assert q.returncode==0
 out=[];missing=[]
 for line in q.stdout.splitlines():
  t=line.strip()
  if '=>'in t:
   z=t.split('=>',1)[1].strip().split(' ',1)[0]
   if z=='not':missing.append(t)
   elif z.startswith('/'):out.append(z)
  elif t.startswith('/')and' ('in t:out.append(t.split(' ',1)[0])
 return dict(resolved=sorted(set(out)),missing=sorted(set(missing)))
def main():
 assert os.sched_getaffinity(0)=={0}and os.environ.get('CUDA_VISIBLE_DEVICES','')==''and os.environ.get('MUJOCO_GL','osmesa')=='osmesa'
 assert all(p.is_file()and not p.is_symlink()for p in FILES)
 names=set().union(*(imports(p)for p in FILES));project={};external={};missing={}
 for n in sorted(names):
  if n in STDLIB or n=='experiments':continue
  ps=[R/'experiments'/n,R/'current'/n,R/'runtime'/n]
  hits=[p for p in ps if p.exists()]+list((R/'experiments').rglob(n+'.py'))
  if hits:project[n]=sorted({str(p.relative_to(R))for p in hits});continue
  o=origin(n)
  if o is None:missing[n]='NO_IMPORT_SPEC'
  else:external[n]=o
 assert not missing,repr(missing)
 roots=sorted({Path(o).parent for o in external.values()if o and Path(o).exists()});libs={}
 for root in roots:
  for so in sorted(root.rglob('*.so*')):
   if so.is_file()and not so.is_symlink():libs[str(so)]=ldd(so)
 print(json.dumps(dict(scope='V2287_STATIC_EXTERNAL_SOURCE_AND_ELF_CLOSURE',python=sys.version,executable=sys.executable,stdlib_imports=sorted(names&STDLIB),project_imports=project,external_origins=external,external_roots=[str(x)for x in roots],elf_dependencies=libs,source_sha256={str(p.relative_to(R)):sha(p.read_bytes())for p in FILES},actual_imports=0,model_native_replay_audit=0,runtime_qualified=not any(v['missing'] for v in libs.values()),unresolved_elf=sorted({m for v in libs.values() for m in v['missing']}),remaining=['fresh source lease','actual initializer/global data','whole writer/error capacity','replay and independent auditor']),separators=(',',':')))
if __name__=='__main__':main()
