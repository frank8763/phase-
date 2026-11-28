"""Driver-wide guard lease, unavailable without fresh independent gate records.

This module creates no admission. The new context and driver still DENY.
"""
import hashlib,json,os,time
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
GATES=('complete_capture_lifecycle','worst_case_capacity','model_initializer','full_runtime_source_closure','original_replay','independent_auditor','remote_source_recovery')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def pinned_json(path,source):
    p=Path(path).absolute();assert p.is_relative_to(R/'runs')and '..'not in p.parts
    for q in [p,*p.parents]:
        if q==R.parent:break
        assert not q.is_symlink()
    assert p.is_file()and p.stat().st_size<=1048576
    name=str(p.relative_to(R));assert source.get(name)==sha(p),'EXEC_GATE_RECORD_NOT_FROZEN'
    return json.loads(p.read_bytes())
def install(authority,window,source,context):
    assert os.sched_getaffinity(0)=={2}and context.remaining(window)>0 and context.ACTIVE_EXEC_GUARD is None
    assert authority.get('runtime_exec_binding_admitted')is True,'RUNTIME_EXEC_NOT_ADMITTED'
    assert authority['assignment']['output']==str(context.O/'actual')
    record=pinned_json(R/authority['runtime_exec_binding_record'],source)
    assert record['namespace']==str(C.relative_to(R))and record['scope']=='NEW_ORIGINAL32_DRIVER_EXEC_LIFETIME'
    assert record['boot_id']==window['boot_id']==Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    assert record['absolute_deadline_unix']==window['absolute_deadline_unix']and record['hard_stop_monotonic']==window['hard_stop_monotonic']
    assert set(record['qualified_gates'])==set(GATES)
    for kind,path in record['qualified_gates'].items():
        proof=pinned_json(R/path,source)
        assert proof['passed']is True and proof['scope']=='QUALIFIED_ORIGINAL_PLANT_PREREQUISITE'and proof['gate_kind']==kind
        assert proof['synthetic_only']is False and proof['dummy_only']is False,'SOFTWARE_FIXTURE_IS_NOT_PLANT_ADMISSION'
    for p in C.glob('*.py'):assert source.get(str(p.relative_to(R)))==sha(p),'DRIVER_BOOTSTRAP_SOURCE_NOT_FROZEN'
    assert not(C/'__pycache__').exists(),'FRESH_DRIVER_NAMESPACE_REQUIRES_NO_STALE_BYTECODE'
    recipes=pinned_json(R/record['recipes_path'],source)
    assert recipes['namespace']==str(C.relative_to(R))and len(recipes['recipes'])==10
    guard_module=context.load('V2266_frozen_driver_exec_guard',C/'exec_guard.py')
    guard=guard_module.ExecGuard(R,source,recipes)
    def qualified_callback(actual_source,actual_recipes):
        assert actual_source==source and actual_recipes==recipes and context.remaining(window)>0
        return 'NEW_SCIENTIFIC_SOURCE_AND_RUNTIME_EXEC_ADMITTED'
    guard.install(admission=qualified_callback)
    context.ACTIVE_EXEC_GUARD=guard
    return guard

def restore(lease,context):
    assert context.ACTIVE_EXEC_GUARD is lease and lease.active
    lease.restore();context.ACTIVE_EXEC_GUARD=None
