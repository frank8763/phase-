"""Source-only symbolic import order for the real dormant runtime roots.

Never imports repository/numerical modules or executes their AST. Deferred
function bodies/conditions are reported explicitly; this is not runtime closure.
"""
import ast,hashlib,json,sys
from pathlib import Path
class Unknown(Exception):pass
class Graph:
    def __init__(self,root,search=()):
        self.root=Path(root).resolve();self.search=list(map(Path,search));self.cache={};self.nodes={};self.edges=[];self.unresolved=[];self.data={};self.deferred=[]
    def safe(self,p):
        p=Path(p).absolute();assert p.is_relative_to(self.root)
        for q in [p,*p.parents]:
            if q==self.root.parent:break
            assert not q.is_symlink(),'SYMLINK_SOURCE'
        return p
    def value(self,n,e):
        if isinstance(n,ast.Constant):return n.value
        if isinstance(n,ast.Name):
            if n.id in e:return e[n.id]
            raise Unknown(n.id)
        if isinstance(n,ast.BinOp)and isinstance(n.op,ast.Div):return Path(self.value(n.left,e))/self.value(n.right,e)
        if isinstance(n,ast.Attribute):
            v=self.value(n.value,e)
            if isinstance(v,Path)and n.attr in {'parent','parents','name','suffix','stem'}:return getattr(v,n.attr)
            if isinstance(v,dict)and n.attr in v:return v[n.attr]
            raise Unknown(ast.unparse(n))
        if isinstance(n,ast.Subscript):return self.value(n.value,e)[self.value(n.slice,e)]
        if isinstance(n,(ast.List,ast.Tuple)):return [self.value(v,e)for v in n.elts]
        if isinstance(n,ast.Call):
            name=ast.unparse(n.func)
            if name in {'Path','str'}and len(n.args)==1:
                v=self.value(n.args[0],e);return Path(v)if name=='Path'else str(v)
            if isinstance(n.func,ast.Attribute)and n.func.attr in {'resolve','absolute'}and not n.args:
                v=self.value(n.func.value,e)
                if isinstance(v,Path):return v.absolute()
            if name in {'load','context.load'}and len(n.args)>=2:
                alias=self.value(n.args[0],e);p=self.safe(self.value(n.args[1],e))
                if p.suffix=='.py'and p.is_file():return self.visit(p,alias,e.get('__path__'),n.lineno)
            raise Unknown(name)
        raise Unknown(type(n).__name__)
    def reference(self,name,owner,line):
        if name in self.cache:
            p=self.cache[name]['__path__'];self.edges.append(dict(owner=owner,line=line,name=name,target=str(p.relative_to(self.root)),cached=True));return self.cache[name]
        for directory in self.search:
            p=directory.joinpath(*name.split('.')).with_suffix('.py')
            if p.is_relative_to(self.root)and p.is_file():return self.visit(p,name,owner,line)
        if name.split('.')[0]in sys.stdlib_module_names or name.split('.')[0]in {'numpy','scipy','mujoco','torch','jax','casadi'}:
            self.edges.append(dict(owner=owner,line=line,name=name,external=True));return {}
        self.unresolved.append(dict(owner=owner,line=line,name=name,search=[str(p.relative_to(self.root))for p in self.search if p.is_relative_to(self.root)]));return {}
    def statement(self,n,e,owner):
        if isinstance(n,ast.Import):
            for a in n.names:e[a.asname or a.name.split('.')[0]]=self.reference(a.name,owner,n.lineno)
        elif isinstance(n,ast.ImportFrom):
            if n.level:self.unresolved.append(dict(owner=owner,line=n.lineno,relative_import=ast.unparse(n)));return
            v=self.reference(n.module,owner,n.lineno)
            for a in n.names:e[a.asname or a.name]=v.get(a.name)if isinstance(v,dict)else None
        elif isinstance(n,(ast.Assign,ast.AnnAssign)):
            try:v=self.value(n.value,e)
            except (Unknown,TypeError,KeyError,IndexError,ValueError):return
            for target in n.targets if isinstance(n,ast.Assign)else[n.target]:
                if isinstance(target,ast.Name):e[target.id]=v
        elif isinstance(n,ast.Expr)and isinstance(n.value,ast.Call):
            c=n.value;name=ast.unparse(c.func)
            if name=='sys.path.insert':
                try:index=self.value(c.args[0],e);directory=Path(self.value(c.args[1],e));self.safe(directory);self.search.insert(index,directory)
                except (Unknown,TypeError,ValueError):self.unresolved.append(dict(owner=owner,line=n.lineno,path_mutation=ast.unparse(n)))
            elif name=='sys.path.append':
                try:self.search.append(self.safe(self.value(c.args[0],e)))
                except (Unknown,TypeError,ValueError):self.unresolved.append(dict(owner=owner,line=n.lineno,path_mutation=ast.unparse(n)))
        elif isinstance(n,(ast.If,ast.For,ast.While,ast.Try,ast.With)):
            self.deferred.append(dict(owner=owner,line=n.lineno,kind=type(n).__name__,reason='condition/control not executed'))
        elif isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
            imports=[dict(line=x.lineno,source=ast.unparse(x))for x in ast.walk(n)if isinstance(x,(ast.Import,ast.ImportFrom))]
            if imports:self.deferred.append(dict(owner=owner,line=n.lineno,kind=type(n).__name__,name=n.name,imports=imports))
    def visit(self,path,alias,owner=None,line=0):
        path=self.safe(path);key=str(path.relative_to(self.root));assert len(self.nodes)<512 or key in self.nodes,'512_ACTUAL_RUNTIME_NODES_LIMIT'
        if owner is not None:self.edges.append(dict(owner=str(owner.relative_to(self.root))if isinstance(owner,Path)else owner,line=line,name=alias,target=key,dynamic_loader=True))
        if alias in self.cache:
            assert self.cache[alias]['__path__']==path,'ALIAS_REBOUND_WITHOUT_DECLARATION'
            return self.cache[alias]
        raw=path.read_bytes();tree=ast.parse(raw,filename=key);e={'__file__':str(path),'__path__':path,'Path':Path};self.cache[alias]=e
        self.nodes[key]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),aliases=sorted(set(self.nodes.get(key,{}).get('aliases',[])+[alias])))
        for n in tree.body:self.statement(n,e,key)
        # Record literal resource reads without evaluating/reading historical
        # source/owner outputs. Only immutable experiments/config data included.
        for n in ast.walk(tree):
            if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr in {'read_text','read_bytes'}:
                try:p=self.safe(self.value(n.func.value,e))
                except (Unknown,TypeError,ValueError,AssertionError):continue
                if p.is_file()and p.is_relative_to(self.root/'experiments')and p.suffix in {'.json','.npz','.xml'}:
                    b=p.read_bytes();self.data[str(p.relative_to(self.root))]=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),referenced_by=key,line=n.lineno,deferred_resource=True)
        return e
    def report(self):
        return dict(schema=1,nodes=self.nodes,edges=self.edges,unresolved=self.unresolved,deferred=self.deferred,config_resources=self.data,actual_repository_modules_executed=0,actual_numeric_native_calls=0,full_runtime_closure_qualified=False,reason='Function calls, conditional imports, exec fragments, ELF and external package closure still require explicit binding; symbolic top-level graph is evidence only')
def actual(root):
    root=Path(root);local=root/'experiments/v2261_protected_driver_close';old=root/'experiments/v1281_partial_reconnection_fixed24'
    g=Graph(root,[local,old,root])
    g.visit(old/'worker_context.py','V2262_exact_worker_context')
    # Explicit real call edge worker_context.science(), not an inferred import.
    g.visit(root/'experiments/v1180_fresh_recovery_chain/chain_tools.py','chain_tools',old/'worker_context.py',96)
    g.visit(local/'runtime_binding.py','V2262_exact_runtime_binding')
    r=g.report();r['roots']=['experiments/v1281_partial_reconnection_fixed24/worker_context.py','experiments/v1180_fresh_recovery_chain/chain_tools.py','experiments/v2261_protected_driver_close/runtime_binding.py'];return r
