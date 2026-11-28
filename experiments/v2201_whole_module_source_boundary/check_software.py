"""Whole-module provenance behavior; execute only the two fixed synthetic files."""
import datetime
import hashlib
import importlib.machinery
import importlib.util
import json
import os
import sys
import time
import types
from boundary import R, C, FixtureBoundary, SourceRefused, production_boundary

P = R / 'runs/v2152_weekend_research_program'

def main():
    assert os.sched_getaffinity(0) == {0}
    start = time.monotonic(); sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    names = ['v2201_fixture_child', 'v2201_fixture_root']; assert not any(n in sys.modules for n in names)
    files = {str((C / n).relative_to(R)): sha(C / n) for n in ['fixture_root.py', 'fixture_child.py']}
    events = []; original_exec = importlib.machinery.SourceFileLoader.exec_module
    original_code = importlib.machinery.SourceFileLoader.get_code
    class Finder:
        def find_spec(self, name, path=None, target=None):
            if name not in names: return None
            filename = C / ('fixture_child.py' if name.endswith('child') else 'fixture_root.py')
            spec = importlib.util.spec_from_file_location(name, filename)
            loader = spec.loader; original_create = loader.create_module
            def create(spec):
                module = original_create(spec) or types.ModuleType(spec.name)
                module.EVENTS = events; return module
            loader.create_module = create
            return spec
    finder = Finder(); sys.meta_path.insert(0, finder)
    positives = []; negatives = []
    def clear():
        for name in names: sys.modules.pop(name, None)
        events.clear()
    def refuse(name, fn):
        try: fn()
        except SourceRefused: negatives.append(name)
        else: raise AssertionError('EXPECTED_REFUSAL:' + name)
        assert importlib.machinery.SourceFileLoader.exec_module is original_exec
        assert importlib.machinery.SourceFileLoader.get_code is original_code
    def run(mapping):
        with FixtureBoundary(mapping) as b:
            result = __import__('v2201_fixture_root')
            return result, b.events
    try:
        module, witnessed = run(files)
        assert module.VALUE == 5 and events == ['child_body', 'root_after_child'] and len(witnessed) == 4
        positives.append('whole_nested_import_preserves_fixture_result_and_order')
        # Already cached bytes are rechecked even if Python skips the loader.
        with FixtureBoundary(files): assert __import__('v2201_fixture_root') is module
        positives.append('cached_pinned_module_identity_preserved_and_bytes_rechecked')
        bad = dict(files); bad[str((C / 'fixture_child.py').relative_to(R))] = '0' * 64
        refuse('cached_child_byte_pin_mismatch_before_entry', lambda: run(bad)); assert len(events) == 2
        clear(); missing = {n: h for n, h in files.items() if n.endswith('fixture_root.py')}
        refuse('missing_nested_source_before_child_or_parent_effect', lambda: run(missing)); assert not events
        clear(); refuse('changed_nested_source_before_child_or_parent_effect', lambda: run(bad)); assert not events
        clear(); bad_root = dict(files); bad_root[str((C / 'fixture_root.py').relative_to(R))] = 'f' * 64
        refuse('changed_root_before_any_effect', lambda: run(bad_root)); assert not events
        refuse('production_unconditionally_refuses', production_boundary)
        assert time.monotonic() - start < 120
        result = dict(passed=True, scope='SYNTHETIC_WHOLE_SOURCE_IMPORT_BOUNDARY_NOT_RUNTIME_BINDING',
            created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
            positives=positives, negatives=negatives, exact_source_compile_bypasses_cached_pyc=True,
            loader_hooks_restored_after_error=True, no_security_sandbox_claim=True,
            cached_check_scope='fixed synthetic fixture source directory only; full production cache check unimplemented',
            original_modules_models_FFI_Source_plant_replay_audit_execution=0,
            production_entry_always_refuses=True, complete_real_source_alias_native_data_closure_qualified=False,
            interpreter=sys.executable, Python=sys.version,
            source_SHA256={str(p.relative_to(R)): sha(p) for p in C.iterdir() if p.is_file()},
            original120_mechanism20_new8_unchanged=True, wall_s=time.monotonic() - start)
        raw = json.dumps(result, sort_keys=True, separators=(',', ':')).encode() + b'\n'; assert len(raw) <= 8192
        out = P / 'WHOLE_MODULE_BOUNDARY_SOFTWARE.json'; assert not out.exists()
        with out.open('xb') as f: f.write(raw)
        print(json.dumps(dict(passed=True, positives=len(positives), negatives=len(negatives), original_execution=0, bytes=len(raw))))
    finally:
        clear(); sys.meta_path.remove(finder)

if __name__ == '__main__': main()
