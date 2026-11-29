"""Future three-site native-null binding. All original admissions still apply."""
import ast,hashlib,json,sys
from pathlib import Path
from experiments.v2302_integrated_psf_capability import owner_entry as old
R=Path(__file__).resolve().parents[2];D=Path(__file__).resolve().parent
BASE=R/'experiments/v2271_joined_initializer_recording_driver'
sha=old.sha
OLD=b'from experiments.v2302_integrated_psf_capability.runtime_domain import validate'
NEW=b'from experiments.v2302_integrated_psf_capability.callback_entry import validate'

def changed(raw,filename):
    """Change exactly one import and prove erasure to the original AST."""
    if raw.count(OLD)!=1:raise ValueError('CALLBACK_RUNTIME_IMPORT_SEAM:'+filename)
    body=raw.replace(OLD,NEW,1)
    before=ast.parse(raw);after=ast.parse(body);hits=0
    for n in ast.walk(after):
        if isinstance(n,ast.ImportFrom)and n.module=='experiments.v2302_integrated_psf_capability.callback_entry'and [a.name for a in n.names]==['validate']:
            n.module='experiments.v2302_integrated_psf_capability.runtime_domain';hits+=1
    if hits!=1 or ast.dump(before,include_attributes=False)!=ast.dump(after,include_attributes=False):
        raise ValueError('CALLBACK_RUNTIME_IMPORT_ERASURE')
    compile(body,filename,'exec',dont_inherit=True)
    return body

def derived_driver():return changed(old.derived_driver(),str(BASE/'driver.py'))
def derived_navigation():return old.derived_navigation()
def derived_snapshot():return changed((D/'snapshot.py').read_bytes(),str(D/'snapshot.py'))
def callback_bodies():
    return {'callback_lifecycle':(D/'lifecycle.py',changed((D/'lifecycle.py').read_bytes(),str(D/'lifecycle.py'))),
            'callback_snapshot':(D/'snapshot.py',derived_snapshot())}
def compile_all():
    from experiments.v2302_integrated_psf_capability.lifecycle import derived_auditor
    result={}
    for name,fn in [('driver.py',derived_driver),('navigation.py',derived_navigation),('audit_component.py',derived_auditor)]:
        raw=fn();compile(raw,str(BASE/name),'exec',dont_inherit=True)
        result[name]=dict(raw=raw,sha256=sha(raw))
    return result

def validate(np,mj,guard):
    """Every selected validation site requires the recovered extra descriptor."""
    import context
    from experiments.v2302_integrated_psf_capability.native_callbacks import validate as checked
    if guard is not context.ACTIVE_EXEC_GUARD:
        raise ValueError('CALLBACK_FOREIGN_SOURCE_GUARD')
    return checked(np,mj,guard,context.SOURCE/'NATIVE_CALLBACK_ELF_BINDING.json',
                   context.GLOBAL_LOCK_FDS)

def generated(files):
    for p in (Path(__file__).absolute(),D/'native_callbacks.py',D/'snapshot.py',
              D/'lifecycle.py',D/'owner_entry.py',D/'join.py'):
        if p.is_symlink()or files.get(str(p.relative_to(R)))!=sha(p.read_bytes()):
            raise ValueError('CALLBACK_ROUTE_SOURCE_SHA:'+str(p))
    values=old.generated(files)
    context=old.replace(values['context'],
        b'from experiments.v2302_integrated_psf_capability.owner_entry import (',
        b'from experiments.v2302_integrated_psf_capability.callback_entry import (')
    context=old.replace(context,b'derived_driver, derived_navigation)',
                        b'derived_driver, derived_navigation, derived_snapshot)')
    context=old.replace(context,b"selected = {C / 'navigation.py': derived_navigation,",
        b"selected = {NEW / 'snapshot.py': derived_snapshot, C / 'navigation.py': derived_navigation,")
    guard=old.replace(values['guard'],
        b'from experiments.v2302_integrated_psf_capability.owner_entry import compile_all',
        b'from experiments.v2302_integrated_psf_capability.callback_entry import compile_all, callback_bodies')
    guard=old.replace(guard,
        b"HERE / ('owner_entry.py' if name=='navigation.py' else ('lifecycle.py' if name=='audit_component.py' else 'join.py'))",
        b"HERE / ('callback_entry.py' if name=='driver.py' else ('owner_entry.py' if name=='navigation.py' else 'lifecycle.py'))")
    marker=b'\n    def pinned(self, path):'
    insertion=b"\n        for role,(origin,raw) in callback_bodies().items():\n            self.add_body(role,raw,str(origin),origin,HERE/'callback_entry.py')\n"
    guard=old.replace(guard,marker,insertion+marker)
    host=old.replace(values['host'],b"namespace(R,Path(__file__).with_name('owner_entry.py'),O/'actual')",
                       b"namespace(R,Path(__file__).with_name('callback_entry.py'),O/'actual')")
    values=dict(context=context,guard=guard,host=host,
                lifecycle=callback_bodies()['callback_lifecycle'][1],
                snapshot=derived_snapshot())
    for name,raw in values.items():
        compile(raw,str(D/({'host':'launch.py','context':'context.py','guard':'guard.py',
                            'lifecycle':'lifecycle.py','snapshot':'snapshot.py'}[name])),'exec',dont_inherit=True)
    return values

def descriptor(files,shared):
    record=old.descriptor(files,shared);values=generated(files)
    record.update({f'callback_{name}_sha256':sha(raw)for name,raw in values.items()})
    return record
def checked(files,record):
    old.checked(files,record)
    values=generated(files)
    for name,raw in values.items():
        if record.get(f'callback_{name}_sha256')!=sha(raw):
            raise ValueError('CALLBACK_ROUTE_DERIVED_SHA:'+name)
    return values
def select(files,record):
    values=checked(files,record)
    context=old.module('context',D/'context.py',values['context'])
    guard=old.module('experiments.v2302_integrated_psf_capability.guard',D/'guard.py',values['guard'])
    old.module('experiments.v2302_integrated_psf_capability.lifecycle',D/'lifecycle.py',values['lifecycle'])
    return context,guard
def owner():
    entry,files,record=old.inputs();context,guard=select(files,record)
    context.admission(context.read(context.O/'PILOT_TASK.json'))
    return entry.main()
def host():
    entry,files,record=old.inputs();values=checked(files,record)
    return old.module('V2323_source_bound_host',D/'launch.py',values['host']).main()
if __name__=='__main__':
    if sys.argv[1:]==['--host']:raise SystemExit(host())
    if sys.argv[1:]:raise ValueError('CALLBACK_ENTRY_ARGUMENTS')
    raise SystemExit(owner())
