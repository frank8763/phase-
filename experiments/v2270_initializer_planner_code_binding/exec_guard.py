"""Module-byte and exact derived-code guard for a future fresh admitted owner.

Code verification is implemented; installation is explicitly not permission.
External package/ELF/data closure must be supplied by separate scientific gates.
"""
import builtins,hashlib,importlib.machinery,marshal,os,sys,threading,types
from pathlib import Path
sha=lambda raw:hashlib.sha256(raw).hexdigest()
from code_identity import code_sha
class ExecGuard:
    def __init__(self,root,source,recipes):
        self.root=Path(root).absolute();self.source=dict(source);self.recipes=recipes
        assert recipes['implementation_cache_tag']==sys.implementation.cache_tag and recipes['compile_optimize']==sys.flags.optimize
        self.derived={r['code_sha256']:r for r in recipes['recipes']};assert len(self.derived)==11
        self.owner=(os.getpid(),threading.get_ident());self.entered=False;self.active=False;self.receipts=[];self.module_codes={}
    def pinned(self,path):
        p=Path(path).absolute();assert p.is_relative_to(self.root)
        for q in [p,*p.parents]:
            if q==self.root.parent:break
            assert not q.is_symlink(),'EXEC_SOURCE_SYMLINK'
        name=str(p.relative_to(self.root));assert name in self.source,'EXEC_SOURCE_UNREGISTERED:'+name
        raw=p.read_bytes();assert sha(raw)==self.source[name],'EXEC_SOURCE_SHA_CHANGED:'+name
        return p,raw
    def check_code(self,code):
        assert isinstance(code,types.CodeType),'EXEC_TEXT_OR_UNCOMPILED_AST_REFUSED'
        digest=code_sha(code)
        if digest in self.derived:
            row=self.derived[digest];_,raw=self.pinned(self.root/row['origin']);assert sha(raw)==row['origin_sha256'],'DERIVED_ORIGIN_RECIPE_SHA_MISMATCH'
            if 'transform_source'in row:
                _,raw=self.pinned(self.root/row['transform_source']);assert sha(raw)==row['transform_source_sha256'],'DERIVED_TRANSFORM_RECIPE_SHA_MISMATCH'
            if row['role'].startswith('factory_runner_seed_'):
                _,raw=self.pinned(self.root/'runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json');assert sha(raw)==row['registry_sha256'],'FACTORY_REGISTRY_RECIPE_SHA_MISMATCH'
            assert code.co_filename==row['filename'],'DERIVED_CODE_FILENAME_CHANGED'
            return dict(kind='exact_derived',role=row['role'],code_sha256=digest,filename=code.co_filename)
        filename=Path(code.co_filename)
        assert filename.is_absolute()and filename.is_relative_to(self.root),'EXEC_UNREGISTERED_FRAGMENT'
        p,raw=self.pinned(filename)
        assert not any((r['role']=='owner_execute_disabled'or r['role'].startswith('factory_runner_seed_'))and p==self.root/r['origin']for r in self.recipes['recipes']),'OWNER_REQUIRES_EXACT_DISABLED_EXEC_RECIPE'
        expected=compile(raw,str(p),'exec',dont_inherit=True,optimize=sys.flags.optimize)
        assert digest==code_sha(expected),'EXEC_NONCANONICAL_MODULE_OR_DERIVED_FRAGMENT'
        return dict(kind='exact_full_module',path=str(p.relative_to(self.root)),code_sha256=digest)
    def install(self,*,admission):
        assert not self.entered;self.entered=True
        assert self.owner==(os.getpid(),threading.get_ident()) and os.sched_getaffinity(0)=={2}
        # Cannot turn source/unit success or a naked boolean into authority.
        assert callable(admission)and admission(self.source,self.recipes)=='NEW_SCIENTIFIC_SOURCE_AND_RUNTIME_EXEC_ADMITTED'
        self.original_exec=builtins.exec;self.original_loader=importlib.machinery.SourceFileLoader.exec_module
        guard=self
        def execute(code,globals=None,locals=None):
            if isinstance(code,types.CodeType)and(code_sha(code)in guard.derived or(Path(code.co_filename).is_absolute()and Path(code.co_filename).is_relative_to(guard.root))):
                guard.receipts.append(guard.check_code(code))
            else:
                # External package code remains under its separate closure;
                # repository fragments must carry registered absolute filenames.
                if not isinstance(code,types.CodeType):raise AssertionError('EXEC_RAW_TEXT_NOT_SOURCE_BOUND')
                if code.co_filename.startswith('<'):raise AssertionError('EXEC_UNREGISTERED_ANONYMOUS_FRAGMENT')
            if globals is None:
                frame=sys._getframe(1);globals=frame.f_globals
                if locals is None:locals=frame.f_locals
            return guard.original_exec(code,globals,locals)
        def loader(instance,module):
            p=Path(instance.path).absolute()
            if p.is_relative_to(guard.root):guard.pinned(p)
            return guard.original_loader(instance,module)
        self.execute=execute;self.loader=loader;builtins.exec=execute;importlib.machinery.SourceFileLoader.exec_module=loader;self.active=True
        return self
    def restore(self):
        assert self.active and self.owner==(os.getpid(),threading.get_ident())
        assert builtins.exec is self.execute and importlib.machinery.SourceFileLoader.exec_module is self.loader
        builtins.exec=self.original_exec;importlib.machinery.SourceFileLoader.exec_module=self.original_loader;self.active=False

    def checked_function(self,code,namespace,*,name,role):
        receipt=self.check_code(code)
        assert receipt['kind']=='exact_derived'and receipt['role']==role
        assert role=='history_guard_FunctionType_code'and name=='history_guard'and code.co_freevars==()
        assert set(namespace)=={'Path','os','sys'}
        assert namespace['Path']is Path and namespace['os']is os and namespace['sys']is sys
        return types.FunctionType(code,namespace,name)

    def validate_initializer_plan(self,code,namespace,name,defaults,closure):
        receipt=self.check_code(code)
        assert receipt['kind']=='exact_derived' and receipt['role']=='initializer_planner_FunctionType_code'
        row=self.derived[receipt['code_sha256']]
        self.pinned(self.root/row['factory_transform_source'])
        assert self.source[row['factory_transform_source']]==row['factory_transform_source_sha256']
        assert type(namespace)is dict and type(name)is str and name=='plan'
        module=sys.modules.get(namespace.get('__name__'))
        assert type(module)is types.ModuleType and vars(module).get('__file__')==str(self.root/row['origin'])
        original=vars(module).get('plan')
        assert type(original)is types.FunctionType and original.__globals__ is vars(module)
        assert set(namespace)==set(vars(module)) and all(namespace[k]is v for k,v in vars(module).items()),'INITIALIZER_NAMESPACE_OBJECT_CHANGED'
        assert code_sha(original.__code__)==row['original_function_code_sha256'] and original.__code__.co_filename==str(self.root/row['origin'])
        assert defaults is original.__defaults__ and closure is original.__closure__ and code.co_freevars==()
        assert name==original.__name__ and closure is None
        return receipt

    def checked_initializer_plan(self,code,namespace,name,defaults=None,closure=None):
        assert self.active and self.owner==(os.getpid(),threading.get_ident()),'INITIALIZER_FUNCTION_REQUIRES_ACTIVE_ADMITTED_LEASE'
        self.validate_initializer_plan(code,namespace,name,defaults,closure)
        return types.FunctionType(code,namespace,name,defaults,closure)
