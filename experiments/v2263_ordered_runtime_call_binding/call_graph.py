"""Source symbolic execution of import plumbing only; no target Python runs.

Compared with V2262 this models spec/module/exec stages, path save/restore,
module aliases and the actual science/configure_owner/bind call sequence.
Numerical calls, native operations and general exec remain unresolved evidence.
"""
import ast,hashlib,importlib.util,json,sys
from pathlib import Path
P=Path(__file__).resolve().parents[2]/'experiments/v2262_runtime_import_binding/import_graph.py'
s=importlib.util.spec_from_file_location('V2263_path_primitives',P);b=importlib.util.module_from_spec(s);s.loader.exec_module(b)
Unknown=b.Unknown
class Fn:
    def __init__(self,node,env):self.node=node;self.env=env
class Spec:
    def __init__(self,name,path):self.name=name;self.path=path
class Module:
    def __init__(self,spec):self.spec=spec;self.env={}
class Ordered(b.Graph):
    SELECT={('worker_context.py','science'),('chain_tools.py','configure_owner'),('runtime_binding.py','bind')}
    def __init__(self,root,search):
        super().__init__(root,search);self.invocations=[];self.dynamic_exec=[];self.unmodeled=[];self.stack=[]
    def value(self,n,e):
        if isinstance(n,ast.Attribute):
            v=self.value(n.value,e)
            if isinstance(v,Module):
                if n.attr in v.env:return v.env[n.attr]
                raise Unknown(ast.unparse(n))
            if isinstance(v,Spec)and n.attr=='loader':return v
            if isinstance(v,dict)and n.attr in v:return v[n.attr]
            if isinstance(v,Path)and n.attr in {'parent','parents','name','suffix','stem'}:return getattr(v,n.attr)
            raise Unknown(ast.unparse(n))
        if isinstance(n,ast.Name)and n.id=='__file__':return e['__file__']
        if isinstance(n,ast.Subscript)and ast.unparse(n.value)=='sys.path':
            if isinstance(n.slice,ast.Slice):return list(self.search)
            return self.search[self.value(n.slice,e)]
        if isinstance(n,ast.Call):
            name=ast.unparse(n.func)
            if name.endswith('spec_from_file_location'):
                return Spec(self.value(n.args[0],e),self.safe(self.value(n.args[1],e)))
            if name.endswith('module_from_spec'):return Module(self.value(n.args[0],e))
            if isinstance(n.func,ast.Attribute)and n.func.attr=='exec_module':
                module=self.value(n.args[0],e);assert isinstance(module,Module)
                module.env=self.visit(module.spec.path,'@spec:'+module.spec.name,e['__path__'],n.lineno,register=False);return None
            if name in {'load','module','context.load'}and len(n.args)>=2:
                alias=self.value(n.args[0],e);path=self.safe(self.value(n.args[1],e))
                fn=e.get(n.func.id)if isinstance(n.func,ast.Name)else None
                register=isinstance(fn,Fn)and 'sys.modules'in ast.unparse(fn.node)
                return self.visit(path,alias,e['__path__'],n.lineno,register=register)
            if name=='json.loads'and n.args:
                v=self.value(n.args[0],e)
                if isinstance(v,str):return json.loads(v)
                raise Unknown(name)
            if isinstance(n.func,ast.Attribute)and n.func.attr in {'read_text','read_bytes'}:
                path=self.safe(self.value(n.func.value,e))
                assert path.is_file()and path.is_relative_to(self.root/'experiments')and path.stat().st_size<=2097152
                raw=path.read_bytes();self.data[str(path.relative_to(self.root))]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),referenced_by=str(e['__path__'].relative_to(self.root)),line=n.lineno)
                return raw.decode()if n.func.attr=='read_text'else raw
            try:fn=self.value(n.func,e)
            except (Unknown,KeyError,TypeError):fn=None
            if isinstance(fn,Fn)and (Path(fn.env['__file__']).name,fn.node.name)in self.SELECT:
                return self.invoke(fn,n.args,n.keywords,e,n.lineno)
            if name in {'exec','compile'}:
                self.dynamic_exec.append(dict(owner=str(e['__path__'].relative_to(self.root)),line=n.lineno,source=ast.unparse(n),qualified=False));raise Unknown('DERIVED_EXEC_REQUIRES_EXACT_CODE_BINDING')
        return super().value(n,e)
    def invoke(self,fn,args,keywords,caller,line):
        signature=(fn.env['__path__'],fn.node.name);assert signature not in self.stack and len(self.stack)<8
        self.stack.append(signature);local=dict(fn.env)
        for p,a in zip(fn.node.args.args,args):
            try:local[p.arg]=self.value(a,caller)
            except (Unknown,TypeError,ValueError,KeyError):pass
        for k in keywords:
            if k.arg:
                try:local[k.arg]=self.value(k.value,caller)
                except (Unknown,TypeError,ValueError,KeyError):pass
        self.invocations.append(dict(owner=str(caller['__path__'].relative_to(self.root)),line=line,target=str(fn.env['__path__'].relative_to(self.root)),function=fn.node.name,definition_line=fn.node.lineno,source_only=True))
        answer=None
        for node in fn.node.body:
            if isinstance(node,ast.Return):
                try:answer=self.value(node.value,local)
                except (Unknown,TypeError,ValueError,KeyError):pass
                break
            self.statement(node,local,str(fn.env['__path__'].relative_to(self.root)))
        self.stack.pop();return answer
    def statement(self,n,e,owner):
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):
            e[n.name]=Fn(n,e);return
        if isinstance(n,ast.Assign):
            if any(isinstance(t,ast.Subscript)and ast.unparse(t.value)=='sys.path'for t in n.targets):
                try:
                    value=self.value(n.value,e)
                    for target in n.targets:
                        if isinstance(target,ast.Subscript)and isinstance(target.slice,ast.Slice):
                            sl=target.slice;lo=None if sl.lower is None else self.value(sl.lower,e);hi=None if sl.upper is None else self.value(sl.upper,e);self.search[slice(lo,hi)]=list(map(Path,value))
                except (Unknown,TypeError,ValueError,KeyError):self.unresolved.append(dict(owner=owner,line=n.lineno,path_mutation=ast.unparse(n)))
                return
            try:value=self.value(n.value,e)
            except (Unknown,TypeError,ValueError,KeyError,IndexError):return
            for target in n.targets:
                if isinstance(target,ast.Name):e[target.id]=value
            return
        if isinstance(n,ast.ImportFrom):
            if n.level:self.unresolved.append(dict(owner=owner,line=n.lineno,relative=ast.unparse(n)));return
            module=self.reference(n.module,owner,n.lineno)
            for a in n.names:
                if a.name=='*':e.update({k:v for k,v in module.items()if not k.startswith('_')})
                else:e[a.asname or a.name]=module.get(a.name)
            return
        if isinstance(n,ast.Try):
            # A failed import is an unresolved result, not an exception branch
            # selected as a successful alternative. Always record finally restore.
            for x in n.body:self.statement(x,e,owner)
            for x in n.finalbody:self.statement(x,e,owner)
            if n.handlers:self.deferred.append(dict(owner=owner,line=n.lineno,kind='exception_handlers_unexecuted'))
            return
        if isinstance(n,ast.Expr)and isinstance(n.value,ast.Call):
            name=ast.unparse(n.value.func)
            if not name.startswith('sys.path.'):
                try:self.value(n.value,e)
                except (Unknown,TypeError,ValueError,KeyError,IndexError):pass
                return
        super().statement(n,e,owner)
    def visit(self,path,alias,owner=None,line=0,register=True):
        path=self.safe(path);key=str(path.relative_to(self.root));assert path.suffix=='.py'and path.is_file()
        if owner is not None:self.edges.append(dict(owner=str(owner.relative_to(self.root))if isinstance(owner,Path)else owner,line=line,name=alias,target=key,register_sys_modules=register))
        if register and alias in self.cache:
            assert self.cache[alias]['__path__']==path,'CONFLICTING_REGISTERED_ALIAS:'+alias
            return self.cache[alias]
        assert len(self.nodes)<512 or key in self.nodes
        raw=path.read_bytes();tree=ast.parse(raw,filename=key);env={'__file__':str(path),'__path__':path,'Path':Path}
        if register:self.cache[alias]=env
        self.nodes[key]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),aliases=sorted(set(self.nodes.get(key,{}).get('aliases',[])+[alias])))
        for node in tree.body:self.statement(node,env,key)
        return env
    def report(self):
        r=super().report();r.update(selected_real_call_sequence=self.invocations,derived_exec_fragments=self.dynamic_exec,static_import_plan_only=True,full_runtime_closure_qualified=False);return r

def actual(root):
    root=Path(root);local=root/'experiments/v2261_protected_driver_close'
    g=Ordered(root,[local,root]);env=g.visit(local/'runtime_binding.py','V2263_runtime_bind')
    caller=dict(env);caller.update(output=root/'runs/V2263_UNCREATED_SYMBOLIC_OUTPUT',window={'normal_end_unix':0},variant='full',prepared_sources={})
    fn=env['bind'];assert isinstance(fn,Fn)
    g.invoke(fn,[ast.Name(id=n,ctx=ast.Load())for n in ['output','window','variant']],[],caller,fn.node.lineno)
    r=g.report();r['actual_root']='experiments/v2261_protected_driver_close/runtime_binding.py:bind';return r
