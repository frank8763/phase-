"""Future Source selector for the immutable V2313 context correction."""
import hashlib,importlib.util,json,sys,types
from pathlib import Path
R=Path(__file__).resolve().parents[2]
D=R/'experiments/v2302_integrated_psf_capability'
P=R/'experiments/v2313_context_dispatch_repair/transform.py'
CTX=D/'context.py'
def digest(raw):return hashlib.sha256(raw).hexdigest()
def body(files,descriptor):
 if type(files)is not dict or type(descriptor)is not dict:
  raise ValueError('CONTEXT_BODY_BINDING_SCHEMA')
 if descriptor.get('scope')!='V2314_EXACT_DERIVED_CONTEXT_BODY':
  raise ValueError('CONTEXT_BODY_BINDING_SCOPE')
 blobs={}
 for p in (Path(__file__).absolute(),P,CTX):
  name=str(p.relative_to(R))
  if p.is_symlink()or not p.is_file():raise ValueError('CONTEXT_BODY_REGULAR_SOURCE')
  raw=p.read_bytes()
  if files.get(name)!=digest(raw):raise ValueError('CONTEXT_BODY_SOURCE_SHA:'+name)
  blobs[name]=raw
 # Execute the exact already-pinned producer; its output independently binds
 # the ORIGINAL preimage, the corrected bytes, and the limited AST change.
 sp=importlib.util.spec_from_file_location('V2314_pinned_context_transform',P)
 m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
 raw=m.source(blobs[str(CTX.relative_to(R))],descriptor['original_context_sha256'])
 if digest(raw)!=descriptor.get('derived_context_sha256'):
  raise ValueError('CONTEXT_BODY_DERIVED_SHA')
 compile(raw,str(CTX),'exec',dont_inherit=True)
 return raw
def select(files,descriptor):
 # Context definitions grant no scientific authority. All original
 # context.binding/entry.main/ExecGuard/REVIEW/dual-lock gates still execute.
 if 'context'in sys.modules:raise ValueError('CONTEXT_BODY_STALE_ALIAS')
 raw=body(files,descriptor)
 m=types.ModuleType('context');m.__file__=str(CTX)
 try:
  sys.modules['context']=m
  exec(compile(raw,str(CTX),'exec',dont_inherit=True),vars(m))
 except BaseException:
  if sys.modules.get('context')is m:del sys.modules['context']
  raise
 m.__phase_context_body_sha256__=digest(raw)
 return m
def run():
 # This selector is useful only in a genuinely NEW Source with complete
 # gates and actual recovery. Never create admission or once metadata here.
 from experiments.v2302_integrated_psf_capability import entry
 freeze=entry.read(entry.S/'SOURCE_FREEZE.json')
 descriptor_path=entry.S/'CONTEXT_BODY_BINDING.json'
 raw=descriptor_path.read_bytes()
 if freeze['files'].get(str(descriptor_path.relative_to(R)))!=digest(raw):
  raise ValueError('CONTEXT_BODY_DESCRIPTOR_UNFROZEN')
 context=select(freeze['files'],json.loads(raw))
 context.admission(context.read(context.O/'PILOT_TASK.json'))
 return entry.main()
if __name__=='__main__':raise SystemExit(run())
