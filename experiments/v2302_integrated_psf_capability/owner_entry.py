"""Future unified host/owner/guard binding. No authority or once is issued here."""
import ast,hashlib,importlib.util,json,sys,types
from pathlib import Path
R=Path(__file__).resolve().parents[2];D=Path(__file__).resolve().parent
BASE=R/'experiments/v2271_joined_initializer_recording_driver'
T=R/'experiments/v2313_context_dispatch_repair/transform.py'
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(raw,old,new):
 if raw.count(old)!=1:raise ValueError('OWNER_SOURCE_SEAM:'+old[:64])
 return raw.replace(old,new,1)
def derived_driver():
 from experiments.v2302_integrated_psf_capability.join import derived_driver as f
 return f()
def derived_navigation():
 from experiments.v2302_integrated_psf_capability.join import derived_navigation as f
 return replace(f(),b'from experiments.v2302_integrated_psf_capability.peer import Client',
 b'from experiments.v2302_integrated_psf_capability.peer_overlay import Client')
def compile_all():
 from experiments.v2302_integrated_psf_capability.lifecycle import derived_auditor
 out={}
 for n,f in [('driver.py',derived_driver),('navigation.py',derived_navigation),('audit_component.py',derived_auditor)]:
  b=f();compile(b,str(BASE/n),'exec',dont_inherit=True)
  out[n]=dict(raw=b,sha256=sha(b))
 return out
def generated(files):
 blobs={}
 for p in (Path(__file__).absolute(),T,D/'context.py',D/'guard.py',D/'launch.py',D/'peer_overlay.py'):
  n=str(p.relative_to(R))
  if p.is_symlink()or files.get(n)!=sha(p.read_bytes()):raise ValueError('OWNER_SOURCE_SHA:'+n)
  blobs[p.name]=p.read_bytes()
 sp=importlib.util.spec_from_file_location('V2316_exact_context_producer',T)
 t=importlib.util.module_from_spec(sp);sp.loader.exec_module(t)
 context=t.source(blobs['context.py'],sha(blobs['context.py']))
 context=replace(context,b'from experiments.v2302_integrated_psf_capability.join import (',
 b'from experiments.v2302_integrated_psf_capability.owner_entry import (')
 guard=replace(blobs['guard.py'],b'from experiments.v2302_integrated_psf_capability.join import compile_all',
 b'from experiments.v2302_integrated_psf_capability.owner_entry import compile_all')
 guard=replace(guard,b'from experiments.v2302_integrated_psf_capability.peer import client_source',
 b'from experiments.v2302_integrated_psf_capability.peer_overlay import client_source')
 # Only the changed navigation producer and changed client receive new producer bindings.
 guard=replace(guard,b"HERE / ('lifecycle.py' if name=='audit_component.py' else 'join.py')",
 b"HERE / ('owner_entry.py' if name=='navigation.py' else ('lifecycle.py' if name=='audit_component.py' else 'join.py'))")
 assert guard.count(b"HERE / 'peer.py'")==2
 guard=guard.replace(b"HERE / 'peer.py'",b"HERE / 'peer_overlay.py'")
 host=replace(blobs['launch.py'],b"namespace(R,Path(__file__).with_name('entry.py'),O/'actual')",
 b"namespace(R,Path(__file__).with_name('owner_entry.py'),O/'actual')")
 values=dict(context=context,guard=guard,host=host)
 for n,b in values.items():compile(b,str(D/({'context':'context.py','guard':'guard.py','host':'launch.py'}[n])),'exec',dont_inherit=True)
 return values
def descriptor(files,shared):
 values=generated(files)
 return dict(shared,owner_context_sha256=sha(values['context']),owner_guard_sha256=sha(values['guard']),owner_host_sha256=sha(values['host']))
def checked(files,record):
 if record.get('scope')!='V2314_EXACT_DERIVED_CONTEXT_BODY':raise ValueError('OWNER_DESCRIPTOR_SCOPE')
 values=generated(files)
 for n,k in [('context','owner_context_sha256'),('guard','owner_guard_sha256'),('host','owner_host_sha256')]:
  if record.get(k)!=sha(values[n]):raise ValueError('OWNER_DERIVED_SHA:'+n)
 return values
def module(name,path,raw):
 if name in sys.modules:raise ValueError('OWNER_STALE_MODULE:'+name)
 m=types.ModuleType(name);m.__file__=str(path)
 try:
  sys.modules[name]=m;exec(compile(raw,str(path),'exec',dont_inherit=True),vars(m))
 except BaseException:
  if sys.modules.get(name)is m:del sys.modules[name]
  raise
 return m
def select(files,record):
 values=checked(files,record)
 context=module('context',D/'context.py',values['context'])
 guard=module('experiments.v2302_integrated_psf_capability.guard',D/'guard.py',values['guard'])
 return context,guard
def inputs():
 from experiments.v2302_integrated_psf_capability import entry
 freeze=entry.read(entry.S/'SOURCE_FREEZE.json');p=entry.S/'CONTEXT_BODY_BINDING.json';b=p.read_bytes()
 if freeze['files'].get(str(p.relative_to(R)))!=sha(b):raise ValueError('OWNER_DESCRIPTOR_UNFROZEN')
 return entry,freeze['files'],json.loads(b)
def owner():
 entry,files,record=inputs();context,guard=select(files,record)
 context.admission(context.read(context.O/'PILOT_TASK.json'))
 return entry.main()
def host():
 entry,files,record=inputs();values=checked(files,record)
 selected=module('V2316_source_bound_host',D/'launch.py',values['host'])
 # Unchanged host.main verifies all genuine late gates and full Source BEFORE once/spawn.
 return selected.main()
if __name__=='__main__':
 if sys.argv[1:]==['--host']:raise SystemExit(host())
 if sys.argv[1:]:raise ValueError('OWNER_ENTRY_ARGUMENTS')
 raise SystemExit(owner())
