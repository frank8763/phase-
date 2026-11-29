"""Passive, source-pinned import policy. Grants no model or runtime authority."""
import hashlib,marshal,os,sys,threading,types
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
digest=lambda c:sha(marshal.dumps(c))
def code_child(code,name):
 rows=[c for c in code.co_consts if isinstance(c,types.CodeType)and c.co_name==name]
 if len(rows)!=1:raise ValueError('IMPORT_CODE_CHILD')
 return rows[0]
def matches(event,args,spec,snapshot,consumed):
 return (not consumed and event=='ctypes.dlopen'and type(args)is tuple
  and len(args)==1 and args[0]is None
  and snapshot==dict(module='ctypes',filename=spec['path'],
   caller_name='__init__',caller_sha256=spec['init_sha256'],
   parent_name='<module>',parent_sha256=spec['module_sha256'],
   same_globals=True,exact_PyDLL=True,name_None=True,handle_None=True))
class ProcessHandleImport:
 def __init__(self,path,expected_sha256,lease):
  p=Path(path).absolute();raw=p.read_bytes()
  if p.is_symlink()or sha(raw)!=expected_sha256:raise ValueError('CTYPES_SOURCE_SHA')
  module=compile(raw,str(p),'exec',dont_inherit=True,optimize=sys.flags.optimize)
  init=code_child(code_child(module,'CDLL'),'__init__')
  self.spec=dict(path=str(p),source_sha256=expected_sha256,
   module_sha256=digest(module),init_sha256=digest(init),
   cache_tag=sys.implementation.cache_tag,optimize=sys.flags.optimize)
  self.lease=lease;self.owner=(os.getpid(),threading.get_ident())
  self.consumed=False;self.receipts=[]
 def hook(self,event,args):
  if not event.startswith('ctypes.'):return
  if (os.sched_getaffinity(0)!={2}or self.owner!=(os.getpid(),threading.get_ident())
   or self.lease is None or not self.lease.active or self.lease.owner!=self.owner):
   raise PermissionError('IMPORT_OWNER_LEASE')
  caller=sys._getframe(1);parent=caller.f_back;g=caller.f_globals
  obj=caller.f_locals.get('self')
  snap=dict(module=g.get('__name__'),filename=caller.f_code.co_filename,
   caller_name=caller.f_code.co_name,caller_sha256=digest(caller.f_code),
   parent_name=parent.f_code.co_name,parent_sha256=digest(parent.f_code),
   same_globals=parent.f_globals is g,
   exact_PyDLL=type(obj)is g.get('PyDLL'),name_None=caller.f_locals.get('name',1)is None,
   handle_None=caller.f_locals.get('handle',1)is None)
  p=Path(self.spec['path'])
  if sha(p.read_bytes())!=self.spec['source_sha256']:raise PermissionError('IMPORT_SOURCE_CHANGED')
  if not matches(event,args,self.spec,snap,self.consumed):
   raise PermissionError('CTYPES_OPERATION_NOT_QUALIFIED')
  # Consume before native dispatch; failure cannot replay this exception.
  self.consumed=True
  self.receipts.append(dict(event=event,process_handle_only=True,
   model_authority=False,symbol_or_function_calls_qualified=False,
   caller_sha256=snap['caller_sha256'],parent_sha256=snap['parent_sha256']))
