"""Software-only generated-code binding checks, NEVER experimental evidence.

NumPy is an explicit empty import double; no array/model/runtime call occurs.
The test owner is a software test double, not source admission. Actual model
initialization, full runtime closure and scientific gates stay unqualified.
"""
import builtins
import hashlib
import json
import gzip
import os
from pathlib import Path
import sys
import threading
import types
from experiments.manual_four_lane import dataclass_binding as d


def check(mode,record):
    original=builtins.exec;module=types.ModuleType('hybrid_planner');module.__file__=str(d.ORIGIN)
    expected=compile(d.ORIGIN.read_bytes(),str(d.ORIGIN),'exec',dont_inherit=True)
    calls=[];denied=[];np=types.ModuleType('numpy')
    class TestOwner:
        active=True;owner=(os.getpid(),threading.get_ident());dataclass_binding=record
        source={'software_test_double':True};recipes={'not_actual_source_admission':True}
        def pinned(self,path):
            p=Path(path)
            if p!=d.ORIGIN:raise ValueError('UNIT_ORIGIN_MISMATCH')
            return p,p.read_bytes()
        def check_code(self,code):
            if d.code_sha(code)!=d.code_sha(expected):raise ValueError('UNIT_WHOLE_MODULE_CODE_MISMATCH')
        def initial_admission(self,*_):
            # Deliberately NOT reused by any actual entry or gate.
            return 'NEW_SCIENTIFIC_SOURCE_AND_RUNTIME_EXEC_ADMITTED'
    owner=TestOwner()
    def importer(name,*args,**kwargs):
        if name=='numpy':return np
        if name.startswith(('mujoco','torch','scipy')):raise ValueError('NO_NUMERIC_IMPORT_IN_SOFTWARE_TEST')
        return builtins.__import__(name,*args,**kwargs)
    module.__dict__['__builtins__']=dict(vars(builtins),__import__=importer)
    def execute(code,globals=None,locals=None):
        frame=sys._getframe(1)
        if type(code)is str:
            if mode=='bad_text':code+='\n# unregistered bytes'
            if mode=='bad_default':d.process_class(frame).__dataclass_fields__['lower'].default=-6.
            if mode=='wrong_globals':globals={}
            try:compiled=d.approve(owner,code,globals,locals,frame)
            except ValueError as error:denied.append(str(error));raise
            row=next(x for x in record['templates']if x['name']==frame.f_locals['name'])
            if d.code_sha(compiled)!=row['code_sha256']:raise ValueError('UNIT_EMITTED_CODE_SHA_MISMATCH')
            calls.append(row['name']);code=compiled
        if globals is None:
            globals=frame.f_globals
            if locals is None:locals=frame.f_locals
        return original(code,globals,locals)
    if 'hybrid_planner'in sys.modules:raise ValueError('NO_EXTERNAL_MODULE_TEST_COLLISION')
    try:
        sys.modules['hybrid_planner']=module;builtins.exec=execute
        exec(expected,vars(module))
    except ValueError:
        if mode=='positive'or not denied:raise
    finally:
        builtins.exec=original;sys.modules.pop('hybrid_planner',None)
    if mode=='positive':
        if set(calls)!={r['name']for r in record['templates']}:raise ValueError('UNIT_SIX_GENERATORS_NOT_CALLED')
        instance=module.Config()
        if instance.lower!=-5.or instance.heading_bins!=72:raise ValueError('UNIT_DEFAULTS_CHANGED')
        try:instance.lower=0.
        except d.dc.FrozenInstanceError:pass
        else:raise ValueError('UNIT_FROZEN_CLASS_NOT_FROZEN')
    elif not denied:raise ValueError('UNIT_NEGATIVE_NOT_REFUSED')
    return dict(mode=mode,generated_calls=calls,refusals=denied)


def main():
    all_bindings=d.prepare_all()
    frozen=json.loads(gzip.decompress((d.HERE/'DATACLASS_DECLARATION_BINDINGS.json.gz').read_bytes()))
    if frozen!=d.descriptor(all_bindings):raise ValueError('ACTUAL_PREPARED_BINDINGS_DIFFER')
    binding=next(r for r in all_bindings['classes']if r['module_name']=='hybrid_planner')
    rows=[check(m,binding)for m in ['positive','bad_text','bad_default','wrong_globals']]
    if any(m in sys.modules for m in ['numpy','torch','mujoco','scipy']):raise ValueError('NUMERIC_MODULE_LOADED')
    result=dict(scope='SOFTWARE_ONLY_CONFIG_GENERATOR_BINDING_TEST_WITH_EXPLICIT_DOUBLES',
        rows=rows,source_origin_sha256=hashlib.sha256(d.ORIGIN.read_bytes()).hexdigest(),
        numerical_imports=0,models=0,actual_native=0,actual_source_or_initializer_once=0,
        algorithm_starts=0,formal48=0,full_runtime_qualified=False,experimental_result=False,
        actual_owner_and_numpy_test_doubles_used=True)
    result.update(declared_classes=len(all_bindings['classes']),generated_functions=sum(len(r['templates'])for r in all_bindings['classes']))
    path=d.R/'runs/manual_config_generator_source/qualification/SCCR/DATACLASS_DECLARATION_SOFTWARE_CHECKS.json'
    if path.exists():raise ValueError('PRESERVE_FIRST_SOFTWARE_CHECK_RECORD')
    path.write_text(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n')
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()
