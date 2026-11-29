"""Sparse selection of three real repairs; admission remains external and DENY.

Reuse unchanged modules at their actual source paths. Never pretend that copying
a namespace qualifies initialization, complete capacity, replay or scientific audit.
"""
import hashlib,importlib.util,os,sys,threading,types
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
BASE=R/'experiments/v2271_joined_initializer_recording_driver'
SCENE=R/'experiments/v2280_full_initializer_guard_lifetime'
SOURCE=R/'runs'/C.name
CERT='V2274_POSTDELETE_CERTIFICATE.json'
REPORT='V2274_EXACT_ELIGIBILITY.json'
sha=lambda raw:hashlib.sha256(raw).hexdigest()

def bind_context():
    assert 'context' not in sys.modules,'FRESH_PROCESS_CONTEXT_REQUIRED'
    assert os.environ.get('PHASE_REPO')==str(R)
    assert os.environ.get('PHASE_FILTER_METHOD') in {'PSF','PCBF'}
    spec=importlib.util.spec_from_file_location('context',BASE/'context.py')
    context=importlib.util.module_from_spec(spec);sys.modules['context']=context
    spec.loader.exec_module(context)
    assert context.C==BASE and context.PRODUCTION_QUALIFIED is False
    context.SOURCE=context.STUDY=SOURCE
    context.O=SOURCE/'assignments'/context.METHOD/context.RID
    context.GLOBAL_LOCK_FDS=()
    # The real admission and peer functions remain the exact original DENY.
    # A qualified new owner must supply independent complete gates; this source
    # join does not install an authority callback or modify old evidence.
    return context

def require_driver_entry():
    import context
    assert os.sched_getaffinity(0)=={2},'SPARSE_DRIVER_REQUIRES_CPU2'
    lease=context.ACTIVE_EXEC_GUARD
    assert lease is not None and lease.active and lease.owner==(os.getpid(),threading.get_ident()),'SPARSE_DRIVER_REQUIRES_REAL_ADMITTED_SOURCE_LEASE'
    lease.pinned(Path(__file__));lease.pinned(C/'driver.py')
    from experiments.v2279_joined_independent_auditor_binding.joined import verify_locks
    verify_locks(context.GLOBAL_LOCK_FDS)
    assert context.SOURCE==SOURCE and context.C==BASE

def make_quota(output,limits,source):
    import context
    lease=context.ACTIVE_EXEC_GUARD
    assert lease is not None and lease.active and lease.source==source
    assert Path(output)==context.O/'actual'
    from experiments.v2275_exact_cleanup_credit_census.binding import bind
    from experiments.v2275_exact_cleanup_credit_census.census import CERT_SHA,REPORT_SHA
    inputs=[]
    for name,digest in [(CERT,CERT_SHA),(REPORT,REPORT_SHA)]:
        p=SOURCE/name;lease.pinned(p);raw=p.read_bytes()
        assert sha(raw)==digest,'EXACT_PRIOR_CLEANUP_INPUT_REQUIRED'
        inputs.append(raw)
    cls,census=bind(output,certificate_raw=inputs[0],eligibility_raw=inputs[1])
    # resources.prepare imports quota.base directly. It must see the SAME base
    # object whose measure was rebound by bind(), rather than an old census.
    base=cls.prepare_grant.__globals__['base']
    assert base.measure.__self__ is census
    alias=types.ModuleType('quota');alias.__file__=str(Path(__file__))
    alias.EvidenceQuota=cls;alias.base=base;alias.census=census
    assert 'quota' not in sys.modules,'STALE_QUOTA_MODULE_REFUSED'
    sys.modules['quota']=alias
    quota=cls(output,limits)
    assert quota.__class__ is alias.EvidenceQuota
    return quota

def physical_binding(output):
    # Same original physical binding except explicit corrected scene selection.
    import ast,numpy as np
    from types import SimpleNamespace
    import context
    bound=context.load('v1423_complete_frozen_adapter_binding',R/'experiments/v1115_coupled_complete_source/bindings.py');Adapter=bound.Adapter
    pinpath=R/'experiments/v1179_frozen_recovery_native/recovery_tools.py'
    pin=next(x for x in ast.parse(pinpath.read_text()).body if isinstance(x,ast.FunctionDef)and x.name=='pin')
    scope=dict(Path=Path,os=os);exec(compile(ast.Module(body=[pin],type_ignores=[]),str(pinpath),'exec'),scope)
    old=SimpleNamespace(np=np,pin=scope['pin'])
    factory=context.load('V2282_corrected_initializer_scene',SCENE/'scene_binding.py');factory.O=output.parent
    assert factory.ACTIVE_EXEC_GUARD is context.ACTIVE_EXEC_GUARD
    for name in ['scene_binding.py','factory.py','arena.py','SCENE_CASES.json','KNOWN_FIELD.json']:
        context.ACTIVE_EXEC_GUARD.pinned(SCENE/name)
    replay=context.load('v1423_exact_applied_control_replay',R/'experiments/v882_runtime_evidence_repair/physical.py').replay
    assert Path(Adapter.compute.__code__.co_filename).resolve()==R/'experiments/v1114_coupled_steering_mode/coupled_control.py'
    return old,Adapter,factory,replay

def reserve_independent_audit(quota):
    from experiments.v2279_joined_independent_auditor_binding.joined import reserve_cold
    reserve_cold(quota)

def independent_audit(task,result,source,*,predictive_arrays,quota,save_byte_proof):
    import context
    from experiments.v2279_joined_independent_auditor_binding.joined import audit
    return audit(task,result,source,predictive_arrays=predictive_arrays,
                 quota=quota,save_byte_proof=save_byte_proof,
                 global_lock_fds=context.GLOBAL_LOCK_FDS)
