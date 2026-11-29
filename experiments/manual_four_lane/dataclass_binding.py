"""Exact generated-code recipes for ONE frozen, literal Config declaration.

No arbitrary raw exec is admitted. Construction uses only stdlib and the
unchanged class AST; live admission additionally checks owner/clock/locks,
stdlib code, module bytes, caller module frame, actual class/defaults/globals.
This is a source binding, never a model or scientific gate by itself.
"""
import ast
import builtins
import copy
import dataclasses as dc
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import types

R=Path(__file__).resolve().parents[2]
ORIGIN=R/'runtime/mk-mini/experiments/phase_rpccr_p0b68_v1/hybrid_planner.py'
HERE=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()


def code_sha(code):
    from experiments.v2271_joined_initializer_recording_driver.code_identity import code_sha as digest
    return digest(code)


def encode_value(value,cls):
    if value is cls:return dict(identity='declared_source_class')
    if value is object:return dict(identity='builtins.object')
    if value is dc.FrozenInstanceError:return dict(identity='stdlib.FrozenInstanceError')
    if value is dc._HAS_DEFAULT_FACTORY:return dict(identity='stdlib.HAS_DEFAULT_FACTORY')
    if value is dc.MISSING:return dict(identity='stdlib.MISSING')
    if value is None:return dict(type='NoneType',value=None)
    if type(value)in (str,int,bool):return dict(type=type(value).__name__,value=value)
    if type(value)is float:return dict(type='float',hex=value.hex())
    raise ValueError('UNSUPPORTED_GENERATED_NAMESPACE_VALUE:'+type(value).__name__)


def class_spec(cls):
    if type(cls)is not type or cls.__name__!='Config'or cls.__qualname__!='Config'or cls.__bases__!=(object,):
        raise ValueError('EXACT_DECLARED_CONFIG_CLASS_REQUIRED')
    p=cls.__dataclass_params__
    flags={n:getattr(p,n)for n in ['init','repr','eq','order','unsafe_hash','frozen']}
    rows=[]
    for name,f in cls.__dataclass_fields__.items():
        if type(f)is not dc.Field or f.default_factory is not dc.MISSING:
            raise ValueError('EXACT_LITERAL_DATACLASS_FIELDS_ONLY')
        rows.append(dict(name=name,type=encode_value(f.type,cls),default=encode_value(f.default,cls),
            init=f.init,repr=f.repr,hash=f.hash,compare=f.compare,kw_only=f.kw_only,
            metadata=dict(f.metadata)))
    return dict(flags=flags,fields=rows)


def process_class(frame):
    while frame is not None:
        if frame.f_code is dc._process_class.__code__:return frame.f_locals['cls']
        frame=frame.f_back
    raise ValueError('ACTUAL_STDLIB_DATACLASS_CLASS_FRAME_REQUIRED')


def prepare():
    """Pure stdlib recipe construction, no selected-module/numerical import."""
    raw=ORIGIN.read_bytes();tree=ast.parse(raw,filename=str(ORIGIN))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef)and n.name=='Config')
    expected=ast.parse('@dataclass(frozen=True)\nclass Config: pass').body[0].decorator_list
    if cls.bases or cls.keywords or ast.dump(ast.Module(body=cls.decorator_list,type_ignores=[]),include_attributes=False)!=ast.dump(ast.Module(body=expected,type_ignores=[]),include_attributes=False):
        raise ValueError('UNCHANGED_FROZEN_CONFIG_DECLARATION_REQUIRED')
    for node in cls.body:
        if not(isinstance(node,ast.AnnAssign)and isinstance(node.target,ast.Name)
               and isinstance(node.annotation,ast.Name)and node.annotation.id in {'float','int'}
               and isinstance(ast.literal_eval(node.value),(int,float))):
            raise ValueError('CONFIG_RECIPE_ONLY_LITERAL_NUMERIC_FIELDS')
    module=types.ModuleType('hybrid_planner');module.__file__=str(ORIGIN);module.dataclass=dc.dataclass
    if 'hybrid_planner'in sys.modules:raise ValueError('FRESH_CONFIG_RECIPE_MODULE_REQUIRED')
    original=builtins.exec;records={};captured=[]
    def execute(code,globals=None,locals=None):
        frame=sys._getframe(1)
        if type(code)is str:
            if frame.f_code is not dc._create_fn.__code__:raise ValueError('UNEXPECTED_RECIPE_RAW_EXEC')
            actual=process_class(frame);name=frame.f_locals['name']
            if globals is not vars(module)or type(locals)is not dict or locals:
                raise ValueError('RECIPE_GENERATOR_NAMESPACE_CHANGED')
            filename=str(ORIGIN)+'::dataclass:'+name
            records[name]=dict(name=name,text=code,text_sha256=sha(code.encode()),filename=filename,
                code_sha256=code_sha(compile(code,filename,'exec',dont_inherit=True)),
                namespace={k:encode_value(v,actual)for k,v in frame.f_locals['locals'].items()})
            captured.append(class_spec(actual))
        if globals is None:
            globals=frame.f_globals
            if locals is None:locals=frame.f_locals
        return original(code,globals,locals)
    syntax=ast.Module(body=[ast.ImportFrom(module='__future__',names=[ast.alias(name='annotations')],level=0),copy.deepcopy(cls)],type_ignores=[])
    try:
        sys.modules['hybrid_planner']=module;builtins.exec=execute
        exec(compile(ast.fix_missing_locations(syntax),str(ORIGIN),'exec',dont_inherit=True),vars(module))
    finally:
        builtins.exec=original;sys.modules.pop('hybrid_planner',None)
    if set(records)!={'__init__','__repr__','__eq__','__setattr__','__delattr__','__hash__'}:
        raise ValueError('EXACT_SIX_CONFIG_GENERATED_FUNCTIONS_REQUIRED')
    spec=class_spec(module.Config)
    if any(v!=spec for v in captured):raise ValueError('CONFIG_FIELD_SPEC_CHANGED_DURING_GENERATION')
    binding=dict(scope='EXACT_FROZEN_HYBRID_CONFIG_DATACLASS_SOURCE_BINDING_ONLY',
        origin=str(ORIGIN.relative_to(R)),origin_sha256=sha(raw),class_name='Config',module_name='hybrid_planner',
        class_spec=spec,stdlib_path=dc.__file__,stdlib_sha256=sha(Path(dc.__file__).read_bytes()),
        stdlib_create_fn_code_sha256=code_sha(dc._create_fn.__code__),
        stdlib_process_class_code_sha256=code_sha(dc._process_class.__code__),
        templates=[v for _,v in sorted(records.items())],numerical_imports=0,models=0,
        algorithm_starts=0,full_runtime_qualified=False)
    return binding


def approve(guard,text,globals_,locals_,frame):
    if not guard.active or guard.owner!=(os.getpid(),threading.get_ident()):
        raise ValueError('GENERATED_CODE_REQUIRES_ACTIVE_OWNED_SOURCE_LEASE')
    record=guard.dataclass_binding
    if type(frame)is not types.FrameType or frame.f_code is not dc._create_fn.__code__ or frame.f_globals is not vars(dc):
        raise ValueError('RAW_EXEC_REQUIRES_EXACT_STDLIB_GENERATOR_FRAME')
    if (sha(Path(dc.__file__).read_bytes())!=record['stdlib_sha256']
            or code_sha(dc._create_fn.__code__)!=record['stdlib_create_fn_code_sha256']
            or code_sha(dc._process_class.__code__)!=record['stdlib_process_class_code_sha256']):
        raise ValueError('DATACLASS_STDLIB_CHANGED')
    cls=process_class(frame);module=sys.modules.get(cls.__module__)
    if (cls.__module__!='hybrid_planner'or type(module)is not types.ModuleType
            or globals_ is not vars(module)or frame.f_locals['globals']is not globals_
            or type(locals_)is not dict or locals_ or class_spec(cls)!=record['class_spec']):
        raise ValueError('GENERATED_SOURCE_CLASS_FIELDS_OR_GLOBALS_CHANGED')
    origin,raw=guard.pinned(Path(module.__file__))
    if origin!=ORIGIN or sha(raw)!=record['origin_sha256']:
        raise ValueError('EXACT_CANONICAL_CONFIG_MODULE_REQUIRED')
    caller=frame.f_back;found=False
    while caller is not None:
        if caller.f_code.co_name=='<module>'and caller.f_code.co_filename==module.__file__:
            guard.check_code(caller.f_code);found=True;break
        caller=caller.f_back
    if not found:raise ValueError('ACTUAL_PINNED_DECLARING_MODULE_FRAME_REQUIRED')
    name=frame.f_locals['name'];row=next((v for v in record['templates']if v['name']==name),None)
    if (row is None or type(text)is not str or sha(text.encode())!=row['text_sha256']
            or text!=row['text']
            or {k:encode_value(v,cls)for k,v in frame.f_locals['locals'].items()}!=row['namespace']):
        raise ValueError('GENERATED_TEXT_OR_TYPED_NAMESPACE_CHANGED')
    if guard.initial_admission(guard.source,guard.recipes)!='NEW_SCIENTIFIC_SOURCE_AND_RUNTIME_EXEC_ADMITTED':
        raise ValueError('GENERATED_CODE_REQUIRES_CURRENT_REAL_ADMISSION')
    return compile(text,row['filename'],'exec',dont_inherit=True)
