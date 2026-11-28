"""Exact method-local math modules; no global alias exchange or numerical imports."""
import ast,builtins,hashlib,math,threading,types
from pathlib import Path
R=Path(__file__).resolve().parents[2]
DIRECTORIES={'PSF':'experiments/v2151_psf_wrapper_identity_binding',
             'PCBF':'experiments/v2141_pcbf_progress_scope'}
CORE_SHA={'PSF':'dd8c34a1381bcc8b7b0097981945e85fe7f595243aebc7dc501b675e569c66cb',
          'PCBF':'53ecca457a2035c53f98c4e3aaba23e0ad01381dd0a7b0ed98351ec845465825'}
NOMINAL_SHA='4d4489fa8e4e2b3181a13e0e44b46f41b2e368878073d12394c41ef2780bc196'
ORDER=('geometry','kinematics','oracle','filter')

def read_bound(name,source):
    p=R/name;assert p.is_file()and not p.is_symlink()
    raw=p.read_bytes();assert len(raw)<65536 and source.get(name)==hashlib.sha256(raw).hexdigest(),'MATH_SOURCE_BINDING'
    return raw

def compile_module(name,path,raw,imports):
    tree=ast.parse(raw,filename=str(path))
    # These exact sources have only math/local imports, definitions and finite
    # constant expressions at module level. Refuse an enlarged import domain.
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):assert all(n.name in imports for n in node.names),'UNDECLARED_MATH_IMPORT'
        elif isinstance(node,ast.ImportFrom):assert node.level==0 and node.module in imports,'UNDECLARED_MATH_FROM'
    def local_import(module,globals=None,locals=None,fromlist=(),level=0):
        assert level==0 and module in imports,'MATH_IMPORT_OUTSIDE_PRIVATE_DOMAIN'
        return imports[module]
    own_builtins=dict(vars(builtins));own_builtins['__import__']=local_import
    module=types.ModuleType(name);module.__file__=str(path)
    module.__dict__['__builtins__']=own_builtins
    exec(compile(tree,str(path),'exec'),module.__dict__)
    return module

class FilterMathPair:
    def __init__(self,source):
        assert type(source)is dict;self.source=dict(source);self.cores={};self.owner=threading.get_ident()
        self.modules={};self.raw={}
        paths={method:{key:directory+'/'+key+'.py'for key in (*ORDER,'nominal')}for method,directory in DIRECTORIES.items()}
        for method,names in paths.items():
            for key,path in names.items():self.raw[path]=read_bound(path,self.source)
            assert hashlib.sha256(self.raw[names['filter']]).hexdigest()==CORE_SHA[method],'WRONG_REGISTERED_METHOD_CORE'
            assert hashlib.sha256(self.raw[names['nominal']]).hexdigest()==NOMINAL_SHA,'UNSHARED_NOMINAL_SOURCE'
        assert self.raw[paths['PSF']['nominal']]==self.raw[paths['PCBF']['nominal']]
        self.nominal=compile_module('shared_original_nominal',R/paths['PSF']['nominal'],self.raw[paths['PSF']['nominal']],{'math':math})
        for method,names in paths.items():
            imported={'math':math};modules={}
            for key in ORDER:
                module=compile_module(method+'_private_'+key,R/names[key],self.raw[names[key]],dict(imported))
                imported[key]=module;modules[key]=module
            self.modules[method]=types.SimpleNamespace(**modules)
            self.cores[method]=modules['filter'].solve
        self.nominal_command=self.nominal.command;self.reanchor=self.nominal.reanchor

    def _bound(self):
        assert threading.get_ident()==self.owner,'SINGLE_MATH_OWNER_THREAD'
        for name,raw in self.raw.items():assert read_bound(name,self.source)==raw,'MATH_SOURCE_CHANGED_AFTER_BIND'
        assert self.nominal.command is self.nominal_command and self.nominal.reanchor is self.reanchor
        for method,m in self.modules.items():
            assert m.filter.solve is self.cores[method]
            assert m.filter.values_jac.__globals__['feature']is m.geometry.feature
            assert m.filter.values_jac.__globals__['rollout_jac']is m.kinematics.rollout_jac

    def solve(self,method,np,minimize,case,known,observe):
        # No model or worker authority is acquired here. The qualified future
        # caller retains its original input/solver/count/evidence contracts.
        assert method in self.cores;self._bound()
        return self.cores[method](np,minimize,case,known,method,observe)

    def command(self,packet,selected):
        self._bound();return self.nominal_command(packet,selected)

    def reanchor_route(self,packet,selected):
        self._bound();return self.reanchor(packet,selected)
