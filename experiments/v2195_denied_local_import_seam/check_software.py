"""Finite synthetic behavior checks; original source is parsed/compiled only."""
import ast
import datetime
import dis
import json
import os
import sys
import time
import types
from seam import R, C, sha, signature, prepare, execute_fixture, execute_original, ImportDenied

P = R / 'runs/v2152_weekend_research_program'

def main():
    assert os.sched_getaffinity(0) == {0}
    begin = time.monotonic()
    out = P / 'LOCAL_IMPORT_SEAM_SOFTWARE.json'
    assert not out.exists()
    fixture = C / 'synthetic.py'; path = str(fixture.relative_to(R)); h = sha(fixture)
    one = prepare(path, h, ['Base', 'Child', 'allocate', 'plain_import'])
    assert one['required'] == {'EVENTS', 'OFFSET'}
    events = []
    objects, imports = execute_fixture(one, {'EVENTS': events, 'OFFSET': 3})
    assert not imports and not events
    instance = objects['allocate']()
    assert instance.__class__ is objects['Child'] and objects['Child'].__mro__[1] is objects['Base']
    assert instance.advance(4) == 8
    positives = ['definition_without_constructor_import', 'new_allocation_with_inherited_method_and_super']
    sentinel_name = 'phase_v2195_import_side_effect_sentinel'
    assert sentinel_name not in sys.modules
    lookup = []
    class Finder:
        def find_spec(self, fullname, path=None, target=None):
            if fullname == sentinel_name:
                lookup.append('finder')
                raise AssertionError('IMPORT_RESOLVER_REACHED')
    sentinel = types.ModuleType(sentinel_name)
    def missing_attribute(name):
        lookup.append('cached_module_attribute:' + name)
        raise AssertionError('CACHED_MODULE_REACHED')
    sentinel.__getattr__ = missing_attribute
    finder = Finder(); sys.meta_path.insert(0, finder)
    try:
        for cached in (False, True):
            if cached:
                sys.modules[sentinel_name] = sentinel
            for function in (objects['Base'], objects['plain_import']):
                try:
                    function()
                except ImportDenied as error:
                    assert str(error) == 'IMPORT_DENIED_BEFORE_RESOLUTION:' + sentinel_name
                else:
                    raise AssertionError('IMPORT_NOT_REFUSED')
            assert not lookup and not events
    finally:
        sys.meta_path.remove(finder)
        sys.modules.pop(sentinel_name, None)
    assert len(imports) == 4
    positives += ['uncached_import_denied_before_finder', 'cached_import_denied_before_attribute_or_constructor']
    negatives = []
    def denied(name, function):
        try:
            function()
        except (AssertionError, RuntimeError):
            negatives.append(name)
        else:
            raise AssertionError('EXPECTED_REFUSAL:' + name)
    for name in ['negative_class_body', 'negative_default', 'negative_decorator',
                 'negative_dynamic', 'negative_globals', 'negative_attributes',
                 'negative_builtins', 'negative_getattr', 'negative_import_alias',
                 'negative_star', 'negative_relative', 'NegativeBase', 'NegativeBody']:
        denied(name, lambda name=name: prepare(path, h, [name]))
    denied('source_changed', lambda: prepare(path, '0' * 64, ['Base']))
    denied('definition_order', lambda: prepare(path, h, ['Child', 'Base']))
    denied('missing_binding', lambda: execute_fixture(one, {'OFFSET': 3}))
    denied('extra_binding', lambda: execute_fixture(one, {'OFFSET': 3, 'EVENTS': [], 'X': 1}))
    original_path = 'experiments/v856_nav2_foundation/vehicle_control.py'
    original = prepare(original_path, sha(R / original_path), ['Adapter'])
    tree = ast.parse((R / original_path).read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Adapter')
    assert original['AST_sha256']['Adapter'] == signature(cls)
    assert original['required'] == {'np', 'math'}
    assert original['local_imports'] == [(11, 'from actuator_commands import CommandMap')]
    def instructions(code):
        result = list(dis.get_instructions(code))
        for value in code.co_consts:
            if isinstance(value, types.CodeType):
                result.extend(instructions(value))
        return result
    opcodes = [i.opname for i in instructions(original['code'])]
    assert opcodes.count('IMPORT_NAME') == 1 and opcodes.count('IMPORT_FROM') == 1
    denied('original_fixture_execution', lambda: execute_fixture(original, {'np': None, 'math': None}))
    denied('production_unconditionally_refuses', lambda: execute_original(original))
    old = json.loads((P / 'EXPLICIT_LINKER_SOFTWARE.json').read_text())
    for relative, expected in old['source_SHA256'].items():
        assert sha(R / relative) == expected, 'OLD_V2193_CHANGED'
    assert time.monotonic() - begin < 120
    report = dict(
        passed=True, scope='SYNTHETIC_DENY_BEFORE_IMPORT_NOT_ORIGINAL_BINDING_QUALIFICATION',
        created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        boot_id=(__import__('pathlib').Path('/proc/sys/kernel/random/boot_id')).read_text().strip(),
        positives=positives, negatives=negatives, synthetic_import_attempts_denied=imports,
        synthetic_resolver_or_cached_attribute_side_effects=lookup,
        original_source_parsed_syntax_compiled_only=dict(path=original_path, source_sha256=original['source_sha256'],
            class_AST_sha256=original['AST_sha256'], retained_local_imports=original['local_imports'],
            IMPORT_NAME=opcodes.count('IMPORT_NAME'), IMPORT_FROM=opcodes.count('IMPORT_FROM')),
        original_class_module_function_model_FFI_Source_plant_replay_audit_execution=0,
        complete_actual_global_data_alias_MRO_binding_qualified=False,
        production_entry_unconditionally_refuses=True, Python_security_sandbox_claimed=False,
        tested_V2193_source_unchanged=True, formal120_mechanism20_new8_unchanged=True,
        source_SHA256={str(p.relative_to(R)): sha(p) for p in C.iterdir() if p.is_file()},
        wall_s=time.monotonic() - begin)
    raw = json.dumps(report, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    assert len(raw) <= 8192
    with out.open('xb') as f:
        f.write(raw)
    print(json.dumps(dict(passed=True, positives=len(positives), negatives=len(negatives), bytes=len(raw), original_execution=0)))

if __name__ == '__main__':
    main()
