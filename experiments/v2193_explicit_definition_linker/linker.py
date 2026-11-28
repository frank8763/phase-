"""Explicit source slices. Production execution is permanently denied here."""
import ast,builtins,hashlib,symtable
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
FORBIDDEN_BUILTINS={'__import__','eval','exec','compile','open','input','globals','locals','breakpoint'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def signature(n):return hashlib.sha256(ast.dump(n,include_attributes=False).encode()).hexdigest()
def globals_in(table):
 names={s.get_name()for s in table.get_symbols()if s.is_global()and s.is_referenced()}
 for child in table.get_children():names.update(globals_in(child))
 return names

def prepare_slice(relative,expected_sha256,names):
 p=R/relative;assert p.resolve().is_relative_to(R)and not p.is_symlink()and sha(p)==expected_sha256,'SLICE_SOURCE_CHANGED'
 assert type(names)is list and names and len(names)==len(set(names))and len(names)<=64
 raw=p.read_text();tree=ast.parse(raw,filename=str(p));by_name={}
 for n in tree.body:
  if isinstance(n,(ast.FunctionDef,ast.ClassDef))and n.name in names:
   assert n.name not in by_name,'DUPLICATE_TOPLEVEL_DEFINITION';by_name[n.name]=n
 assert set(by_name)==set(names),'MISSING_EXACT_DEFINITION'
 nodes=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))and n.name in by_name]
 assert [n.name for n in nodes]==names,'SOURCE_DEFINITION_ORDER_REQUIRED'
 sliced=ast.Module(body=nodes,type_ignores=[]);text=ast.unparse(sliced);symbols=symtable.symtable(text,str(p),'exec')
 required=globals_in(symbols)-set(names)-set(dir(builtins))
 for n in nodes:
  header=list(n.decorator_list)
  if isinstance(n,ast.ClassDef):header.extend(n.bases);header.extend(k.value for k in n.keywords)
  else:header.extend(n.args.defaults);header.extend(v for v in n.args.kw_defaults if v is not None)
  required.update(x.id for h in header for x in ast.walk(h)if isinstance(x,ast.Name)and isinstance(x.ctx,ast.Load)and x.id not in names and x.id not in dir(builtins))
 for n in ast.walk(sliced):
  assert not isinstance(n,(ast.Import,ast.ImportFrom)),'IMPLICIT_IMPORT_IN_SELECTED_BODY'
  if isinstance(n,ast.Name)and isinstance(n.ctx,ast.Load):assert n.id not in FORBIDDEN_BUILTINS,'UNTRACKED_NAMESPACE_OR_IO_BUILTIN'
 code=compile(sliced,str(p),'exec')  # Never executed by preparation.
 return dict(path=relative,source_sha256=expected_sha256,names=names[:],required=required,node_sha256={n.name:signature(n)for n in nodes},code=code)

def plan_graph(modules,*,external_names):
 assert type(modules)is dict and modules and len(modules)<=64
 assert type(external_names)is set and all(type(n)is str for n in external_names)
 edges={};out=[]
 for name,item in modules.items():
  assert set(item)=={'slice','bindings'};one=item['slice'];bindings=item['bindings'];assert set(bindings)==one['required'],'EXPLICIT_NAMESPACE_INCOMPLETE_OR_EXTRA:'+name
  deps=set()
  for target,ref in bindings.items():
   assert type(ref)is tuple and len(ref)==2
   module,export=ref
   if module=='EXTERNAL':assert export in external_names,'UNDECLARED_EXTERNAL'
   else:
    assert module in modules and export in modules[module]['slice']['names'],'UNDECLARED_GRAPH_EXPORT'
    deps.add(module)
  edges[name]=deps
 todo=set(modules)
 while todo:
  ready=sorted(n for n in todo if edges[n].isdisjoint(todo));assert ready,'DEPENDENCY_CYCLE'
  out.extend(ready);todo.difference_update(ready)
 return tuple(out)

def execute_synthetic_only(modules,*,external):
 order=plan_graph(modules,external_names=set(external))
 assert all((R/item['slice']['path']).resolve()==C/'synthetic.py'for item in modules.values()),'ORIGINAL_DEFINITION_EXECUTION_REFUSED'
 objects={}
 for name in order:
  item=modules[name];one=item['slice'];assert sha(R/one['path'])==one['source_sha256']
  env={'__builtins__':{k:v for k,v in vars(builtins).items()if k not in FORBIDDEN_BUILTINS},'__name__':'phase_synthetic_'+name,'__file__':str(R/one['path'])}
  for target,(module,export)in item['bindings'].items():env[target]=external[export]if module=='EXTERNAL'else objects[module][export]
  exec(one['code'],env);objects[name]={n:env[n]for n in one['names']}
 return objects

def execute_original(*args,**kwargs):
 raise RuntimeError('ORIGINAL_RUNTIME_AUTHORITY_NOT_IMPLEMENTED_NO_SOURCE_OR_OWNER_ADMISSION')
