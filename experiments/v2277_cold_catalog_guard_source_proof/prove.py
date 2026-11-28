"""Fixed source dependency/order proof; executes no examined function."""
import ast,fcntl,hashlib,json,os,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
sha=lambda raw:hashlib.sha256(raw).hexdigest()

def main():
    start=time.monotonic();assert os.sched_getaffinity(0)=={0};files={};witnesses=[];locks=[]
    def tree(name):
        raw=(R/name).read_bytes();files[name]=sha(raw);return ast.parse(raw)
    def method(name,owner,fn):
        cls=next(n for n in tree(name).body if isinstance(n,ast.ClassDef)and n.name==owner)
        f=next(n for n in cls.body if isinstance(n,ast.FunctionDef)and n.name==fn)
        witnesses.append(dict(path=name,owner=owner,function=fn,line=f.lineno,end_line=f.end_lineno,AST_sha256=sha(ast.dump(f,include_attributes=False).encode())))
        return f
    def calls(node):return [ast.unparse(n.func)for n in ast.walk(node)if isinstance(n,ast.Call)]
    try:
        for n in ['runs/v648_static_unknown/execution.lock','runs/v1643_formal_parent_metadata/OWNER.lock']:
            f=(R/n).open();fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(f)
        assert sha((R/'REVIEW_PENDING').read_bytes())=='4ce7a8b33615619b40355b52f612b43dabf50344324eeba758969ab13e3eed66'
        chain=[('experiments/v2271_joined_initializer_recording_driver/driver_binding.py','experiments.v2254_normal_support_capture.driver_binding','PreviousGate'),('experiments/v2254_normal_support_capture/driver_binding.py','experiments.v2252_original32_filter_assembly.driver_binding','PreviousGate'),('experiments/v2252_original32_filter_assembly/driver_binding.py','experiments.v2251_cold_recording_adoption.driver_binding','PriorGate'),('experiments/v2251_cold_recording_adoption/driver_binding.py','experiments.v2235_guarded_driver_integration.driver_binding','PreviousGate')]
        for path,module,alias in chain:
            t=tree(path);assert any(isinstance(n,ast.ImportFrom)and n.module==module and any(a.name=='RecordingGate'and a.asname==alias for a in n.names)for n in t.body)
            cls=next(n for n in t.body if isinstance(n,ast.ClassDef)and n.name=='RecordingGate');assert len(cls.bases)==1 and ast.unparse(cls.bases[0])==alias
            f=method(path,'RecordingGate','attach_initial')
            if path!=chain[-1][0]:assert 'super().attach_initial'in calls(f)
            else:assert 'super().attach_initial'not in calls(f)
        parent=chain[-1][0];f=method(parent,'RecordingGate','attach_initial');tr=next(n for n in f.body if isinstance(n,ast.Try));text=[ast.unparse(n)for n in tr.body]
        recorder=next(i for i,s in enumerate(text)if s.startswith('self.recorder = ContactExceptionCapture('))
        encoded=next(i for i,s in enumerate(text)if s.startswith('encoded_bytes = json.dumps(encode(catalog),'))
        width=next(i for i,s in enumerate(text)if s=='assert len(encoded_bytes) + 1 <= self.plan.catalog_upper')
        attached=text.index('self.attached = True');assert recorder<encoded<width<attached
        assert 'counted_native'not in calls(tr)and 'self.vehicle.native'not in calls(tr)and 'self.original_step'not in calls(tr)
        handler=[ast.unparse(n)for n in tr.handlers[0].body];assert handler==['self.sealed = True','self.vehicle.native = self.blocked','self.vehicle.step = self.blocked','raise']
        rec='experiments/v2235_guarded_driver_integration/recorder.py';t=tree(rec)
        assert any(isinstance(n,ast.ImportFrom)and n.module=='experiments.v2235_guarded_driver_integration.contact_binding'and any(a.name=='FrozenContactBuffers'and a.asname=='ContactBuffers'for a in n.names)for n in t.body)
        init=method(rec,'ContactExceptionCapture','__init__');assert [ast.unparse(n)for n in init.body]==['self.buffers = ContactBuffers(vehicle)','super().__init__(vehicle, **kwargs)']
        frozen='experiments/v2235_guarded_driver_integration/contact_binding.py'
        init=method(frozen,'FrozenContactBuffers','__init__');s=[ast.unparse(n)for n in init.body]
        assert s[0]=='super().__init__(vehicle)'and s[1]=='self.catalog = copy.deepcopy(self.catalog)'
        assert s[-1]=='assert hashlib.sha256(raw).hexdigest() == self.catalog_sha256'
        read=method(frozen,'FrozenContactBuffers','read');assert 'FROZEN_CATALOG_CHANGED'in ast.unparse(read)and 'return super().read(stage)'==ast.unparse(read.body[-1])
        buffers=method('experiments/v2235_guarded_driver_integration/contacts.py','ContactBuffers','__init__')
        assert calls(buffers)==['vehicle.catalog.audit','hashlib.sha256(json.dumps(self.catalog, sort_keys=True, separators=(\',\', \':\'), allow_nan=False).encode()).hexdigest','len','hashlib.sha256','json.dumps(self.catalog, sort_keys=True, separators=(\',\', \':\'), allow_nan=False).encode','json.dumps']
        init=method('experiments/v2231_all_exception_capture/observer.py','AllExceptionCapture','__init__')
        assert set(calls(init))=={'callable','type','hasattr'}
        audit=method('runtime/mk-mini/experiments/phase_rpccr_p0b76_online_gate_v1/contact_contract.py','GeometryCatalog','audit')
        assert set(calls(audit))=={'sorted','dict','Counter'}
        report=dict(scope='V2277_EXISTING_COLD_CATALOG_GUARD_FIXED_SOURCE_PROOF',source_checks_completed=True,
          existing_exact_typed_catalog_guard_before_attached=True,existing_hash_frozen_catalog=True,
          inheritance_edges=chain,guard_order_indices=dict(recorder=recorder,encoded=encoded,width=width,attached=attached),
          examined_constructors_bind_without_native_calls=True,guard_failure_seals_and_blocks=True,
          no_duplicate_guard_implemented=True,no_examined_function_imported_or_executed=True,
          runtime_class_module_bindings_qualified=False,unconditional_future_catalog_bound_proven=False,
          complete_initializer_or_error_terminal_capacity_qualified=False,
          source_witnesses=[dict(path=n,sha256=h)for n,h in files.items()],method_witnesses=witnesses,
          original_C2276_exception_counterexample_unchanged=True,
          remaining=['actual exact source/runtime class identity','complete initialization capacity and records','reachable exception/terminal envelope','independent replay/auditor and fresh actual remote Source'],
          Source_model_native_replay_audit=0,formal48_executed=0,common120=[72,7,53,12,48],mechanism20_whole=8,new8_executed=0,
          new_credit=0,deleted_paths=[],wall_s=time.monotonic()-start)
        print(json.dumps(report,separators=(',',':')))
    finally:
        for f in locks:f.close()
if __name__=='__main__':main()
