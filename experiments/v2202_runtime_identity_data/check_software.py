"""Synthetic cache/global identity plus original parameter bytes, no model math."""
import datetime
import hashlib
import json
import os
import sys
import time
import types
from pathlib import Path
from domain import R, Domain, Refused, original_runtime

C = Path(__file__).resolve().parent
P = R / 'runs/v2152_weekend_research_program'

def main():
    assert os.sched_getaffinity(0) == {0}; start = time.monotonic()
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    source = C / 'fixture.py'; data = C / 'fixture.json'
    relative = str(source.relative_to(R)); data_relative = str(data.relative_to(R))
    files = {relative: sha(source), data_relative: sha(data)}
    original_data = json.loads((P / 'ORIGINAL_BINDING_GRAPH_DRAFT.json').read_text())['parameter_files_sha256']
    files.update(original_data); domain = Domain(files)
    first = types.ModuleType('synthetic_first'); first.__file__ = str(source)
    second = types.ModuleType('synthetic_second'); second.__file__ = str(source)
    exec(compile(source.read_bytes(), str(source), 'exec'), vars(first))
    exec(compile(source.read_bytes(), str(source), 'exec'), vars(second))
    modules = dict(first=first, shared=first, second=second, builtin=sys)
    cache = domain.cache(modules); assert len(cache['canonical']) == 3
    assert domain.aliases(modules, {'first': relative, 'shared': relative, 'second': relative}, identical=[('first', 'shared')], distinct=[('first', 'second')])
    assert domain.function(first.initial, relative=relative, name='initial', owner=first)
    assert domain.data(data_relative)['label'] == 'synthetic_software_only'
    # Explicit legacy mapping resolves canonical bytes, never an old workspace read.
    old_prefix = '/home/linghu/catkin_ws/src/mk-mini'
    mapped = Domain({}, mounts={old_prefix: 'runtime/mk-mini'})
    assert mapped.canonical(old_prefix + '/__phase_not_read__.py') == 'runtime/mk-mini/__phase_not_read__.py'
    checked = {n: domain.data(n) for n in original_data}
    base = checked['experiments/v1044_curvature_speed_prediction/PARAMETERS.json']
    load = checked['experiments/v1159_bounded_steering_load/PARAMETERS.json']
    assert load['coefficients'][:2] == base['steering_discrete'] and load['smooth_width_rad'] == .015
    negatives = []
    def deny(name, fn):
        try: fn()
        except Refused: negatives.append(name)
        else: raise AssertionError('EXPECTED_REFUSAL:' + name)
    deny('missing_cached_source', lambda: Domain({data_relative: sha(data)}).cache(modules))
    deny('changed_cached_source', lambda: Domain({relative: '0'*64}).cache(modules))
    deny('foreign_alias', lambda: domain.aliases(modules, {'first': data_relative}))
    deny('missing_alias', lambda: domain.aliases(modules, {'missing': relative}))
    deny('distinct_module_objects_not_shared', lambda: domain.aliases(modules, {'first': relative, 'second': relative}, identical=[('first', 'second')]))
    deny('shared_objects_not_distinct_loads', lambda: domain.aliases(modules, {'first': relative, 'shared': relative}, distinct=[('first', 'shared')]))
    deny('same_file_foreign_function_globals', lambda: domain.function(second.initial, relative=relative, name='initial', owner=first))
    deny('wrong_function_name', lambda: domain.function(first.alternate, relative=relative, name='initial', owner=first))
    deny('unlisted_data', lambda: Domain({relative: sha(source)}).data(data_relative))
    deny('data_SHA_mismatch', lambda: Domain({data_relative: '0'*64}).data(data_relative))
    deny('relative_source_path', lambda: domain.verify(relative))
    deny('parent_source_path', lambda: domain.verify(str(R / 'experiments/../runtime/a.py')))
    deny('native_declaration_unpinned', lambda: Domain(files, native={'runtime/nonexistent.so'}))
    deny('JSON_cannot_masquerade_as_native_module', lambda: domain.verify(str(data), module=True))
    deny('mount_escape', lambda: Domain(files, mounts={old_prefix: '../other'}))
    deny('manifest_parent_escape', lambda: Domain({'../bad.py': 'a'*64}))
    deny('production_always_denied', original_runtime)
    assert time.monotonic() - start < 120
    result = dict(passed=True, scope='SYNTHETIC_MODULE_INSTANCE_FUNCTION_GLOBALS_DATA_OWNERSHIP_NOT_ACTUAL_RUNTIME_BINDING',
        created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        positive_checks=6, negative_cases=negatives, synthetic_module_objects_executed=2,
        complete_supplied_canonical_cache_checked=True, original_parameter_JSON_SHA_and_parse_only=original_data,
        original_steering_coeff_sigma_data_comparison=True, real_parameter_expression_evaluation_or_model_step=False,
        external_native_library_and_runtime_closure_qualified=False,
        original_class_module_function_Allocator_Predictor_geometry_FFI_Source_plant_replay_audit_execution=0,
        production_entry_unconditionally_refuses=True, old120_mechanism20_new8_unchanged=True,
        actual_read_interception_or_original_numerical_environment_not_implemented=True,
        python_executable=sys.executable, Python=sys.version,
        source_SHA256={str(q.relative_to(R)): sha(q) for q in C.iterdir() if q.is_file()}, wall_s=time.monotonic()-start)
    raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode()+b'\n'; assert len(raw) <= 8192
    out = P/'RUNTIME_IDENTITY_DATA_SOFTWARE.json'; assert not out.exists()
    with out.open('xb') as f: f.write(raw)
    print(json.dumps(dict(passed=True, positives=6, negatives=len(negatives), original_execution=0, original_parameter_files=len(original_data), bytes=len(raw))))

if __name__ == '__main__': main()
