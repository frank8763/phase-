"""Future unified closure-progress route. All original admissions remain."""
import sys
from pathlib import Path
from experiments.v2302_integrated_psf_capability import callback_entry as parent
from experiments.v2302_integrated_psf_capability.quiescent_progress import changed
R=parent.R;D=parent.D;BASE=parent.BASE
sha=parent.sha;validate=parent.validate
derived_navigation=parent.derived_navigation
derived_snapshot=parent.derived_snapshot
callback_bodies=parent.callback_bodies
def derived_driver():return changed(parent.derived_driver())
def compile_all():
 result=parent.compile_all();raw=derived_driver()
 result['driver.py']=dict(raw=raw,sha256=sha(raw))
 return result
def generated(files):
 for p in (Path(__file__).absolute(),D/'quiescent_progress.py'):
  if p.is_symlink()or files.get(str(p.relative_to(R)))!=sha(p.read_bytes()):
   raise ValueError('CLOSURE_ROUTE_SOURCE_SHA')
 values=parent.generated(files);replace=parent.old.replace
 context=replace(values['context'],
  b'from experiments.v2302_integrated_psf_capability.callback_entry import (',
  b'from experiments.v2302_integrated_psf_capability.closure_route import (')
 guard=replace(values['guard'],
  b'from experiments.v2302_integrated_psf_capability.callback_entry import compile_all, callback_bodies',
  b'from experiments.v2302_integrated_psf_capability.closure_route import compile_all, callback_bodies')
 guard=replace(guard,
  b"HERE / ('callback_entry.py' if name=='driver.py'",
  b"HERE / ('closure_route.py' if name=='driver.py'")
 host=replace(values['host'],
  b"namespace(R,Path(__file__).with_name('callback_entry.py'),O/'actual')",
  b"namespace(R,Path(__file__).with_name('closure_route.py'),O/'actual')")
 result=dict(values,context=context,guard=guard,host=host)
 for name,raw in result.items():
  compile(raw,str(D/({'context':'context.py','guard':'guard.py','host':'launch.py','lifecycle':'lifecycle.py','snapshot':'snapshot.py'}[name])),'exec',dont_inherit=True)
 return result
def descriptor(files,shared):
 record=parent.descriptor(files,shared)
 record.update({f'closure_{name}_sha256':sha(raw)for name,raw in generated(files).items()})
 record['closure_driver_sha256']=sha(derived_driver())
 return record
def checked(files,record):
 parent.checked(files,record);values=generated(files)
 for name,raw in values.items():
  if record.get(f'closure_{name}_sha256')!=sha(raw):raise ValueError('CLOSURE_BODY_SHA:'+name)
 if record.get('closure_driver_sha256')!=sha(derived_driver()):raise ValueError('CLOSURE_DRIVER_SHA')
 return values
def select(files,record):
 values=checked(files,record);module=parent.old.module
 context=module('context',D/'context.py',values['context'])
 guard=module('experiments.v2302_integrated_psf_capability.guard',D/'guard.py',values['guard'])
 module('experiments.v2302_integrated_psf_capability.lifecycle',D/'lifecycle.py',values['lifecycle'])
 return context,guard
def owner():
 entry,files,record=parent.old.inputs();context,guard=select(files,record)
 context.admission(context.read(context.O/'PILOT_TASK.json'))
 return entry.main()
def host():
 entry,files,record=parent.old.inputs();values=checked(files,record)
 return parent.old.module('V2330_source_bound_host',D/'launch.py',values['host']).main()
if __name__=='__main__':
 if sys.argv[1:]==['--host']:raise SystemExit(host())
 if sys.argv[1:]:raise ValueError('CLOSURE_ROUTE_ARGUMENTS')
 raise SystemExit(owner())
