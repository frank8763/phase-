"""Source-declared real allocator global bindings. Never executes originals."""
import ast
import builtins
import datetime
import hashlib
import json
import os
import symtable
import time
from pathlib import Path

R = Path(__file__).resolve().parents[2]
P = R / 'runs/v2152_weekend_research_program'
MODULES = {
 'a856': ('experiments/v856_nav2_foundation/vehicle_control.py', ['Adapter'], [], {}),
 'a949': ('experiments/v949_steering_handoff/vehicle_control.py', ['Adapter'], [], {'old': 'a856'}),
 'a958': ('experiments/v958_hold_steering_contract/vehicle_control.py', ['Adapter'], [], {'base': 'a949'}),
 'a993': ('experiments/v993_steering_transient_diagnosis/vehicle_control.py',
          ['inverse_steering', 'steering', 'Adapter'], ['YAW_GAIN', 'VIRTUAL_RATE', 'MAX_EQUIVALENT_YAW', 'MAX_COMMON'], {'base': 'a958'}),
 'a1035': ('experiments/v1035_signed_timed_input_source/signed_control.py', ['Adapter'], [], {'base': 'a993'}),
 'virtual': ('experiments/v1003_causal_recovery_execution/predictor.py', ['virtual', 'virtual_rate'], [], {}),
 'speed': ('experiments/v1081_transient_speed_guard/governor.py', ['speed_terms'], [], {'kin': 'virtual'}),
 'brake': ('experiments/rpccr_execution_core/braking_reserve.py', ['braking_upper', 'Adapter'],
           ['HARD_SPEED', 'ERROR_RESERVE', 'PREVIEW', 'POLE', 'GAIN', 'POW'], {'signed': 'a1035', 'old': 'speed'}),
 'park': ('experiments/v1108_parked_steering_handoff/parked_control.py', ['Adapter'], [], {'law': 'a1035'}),
 'coupled': ('experiments/v1114_coupled_steering_mode/coupled_control.py', ['SteeringModeRefusal', 'Adapter'],
             ['STEERING_RATE', 'MOTION_SPEED_LIMIT'], {'law': 'a1035'}),
}
# Direct class imports are separate from module-view bindings.
OBJECT_ALIASES = {'park': {'Original': ('brake', 'Adapter')},
                  'coupled': {'Legacy': ('park', 'Adapter')}}
DATA = {
 'speed': {'P': ('experiments/v1081_transient_speed_guard/PARAMETERS.json', None),
           'STEER': ('experiments/v1079_dual_steering_qualification/PARAMETERS.json', 'front_wheels'),
           'SPEED': ('experiments/v1078_saved_ns_retimed/PARAMETERS.json', None)},
 'brake': {'PARAMETERS': ('experiments/v1044_curvature_speed_prediction/PARAMETERS.json', None)},
}
EXTERNAL = {'np': 'numpy', 'math': 'math', 'copy': 'copy'}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def sig(node):
    return hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()

def globals_in(table):
    names = {s.get_name() for s in table.get_symbols() if s.is_global() and s.is_referenced()}
    for child in table.get_children():
        names.update(globals_in(child))
    return names

def targets(node):
    return {n.id for t in node.targets for n in ast.walk(t) if isinstance(n, ast.Name)} if isinstance(node, ast.Assign) else set()

def main():
    assert os.sched_getaffinity(0) == {0}
    start = time.monotonic(); out = P / 'ADAPTER_NAMESPACE_GRAPH.json'; assert not out.exists()
    old = json.loads((P / 'ORIGINAL_BINDING_GRAPH_DRAFT.json').read_text())
    old_classes = {(x['path'], x['class_name']): x for x in old['classes']}
    rows = {}; edges = {}; data = {}
    for key, (relative, definitions, constants, module_aliases) in MODULES.items():
        path = R / relative; tree = ast.parse(path.read_text(), filename=str(path))
        selected = [n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in definitions]
        assert [n.name for n in selected] == definitions, ('DEFINITION_ORDER', key)
        assignments = [n for n in tree.body if targets(n) & set(constants)]
        assert set().union(*(targets(n) for n in assignments)) == set(constants), ('CONSTANT_RECIPE_NAMES', key)
        body = [n for n in tree.body if n in selected or n in assignments]
        module = ast.Module(body=body, type_ignores=[])
        compile(module, str(path), 'exec')  # Syntax compilation ONLY; no exec.
        exports = set(definitions) | set(constants)
        required = globals_in(symtable.symtable(ast.unparse(module), str(path), 'exec')) - exports - set(dir(builtins))
        external = {n: EXTERNAL[n] for n in required if n in EXTERNAL}
        aliases = OBJECT_ALIASES.get(key, {})
        assert required == set(external) | set(module_aliases) | set(aliases) | set(DATA.get(key, {})), ('UNRESOLVED_OR_EXTRA_GLOBAL', key, sorted(required))
        nodes = {n.name: dict(AST_sha256=sig(n), line=n.lineno, end_line=n.end_lineno) for n in selected}
        for n in selected:
            if (relative, n.name) in old_classes:
                old_node = old_classes[(relative, n.name)]
                assert sha(path) == old_node['file_sha256'] and sig(n) == old_node['class_ast_sha256']
        # Pin the actual loader/import statements separately; this does not execute
        # legacy sys.path resolution or establish actual module instance identity.
        provenance = []
        names_to_bind = set(module_aliases) | set(aliases) | set(DATA.get(key, {}))
        for n in tree.body:
            bound = targets(n)
            if isinstance(n, ast.ImportFrom):
                bound |= {a.asname or a.name for a in n.names}
            if bound & names_to_bind:
                provenance.append(dict(names=sorted(bound & names_to_bind), AST_sha256=sig(n), line=n.lineno))
        assert set().union(*(set(x['names']) for x in provenance)) == names_to_bind, ('MISSING_SOURCE_BINDING_RECIPE', key)
        for name, (source, field) in DATA.get(key, {}).items():
            q = R / source; assert not q.is_symlink() and q.stat().st_size < 2097152
            value = json.loads(q.read_text())
            if field is not None: assert field in value
            data[source] = sha(q)
        imports = [dict(line=n.lineno, AST_sha256=sig(n), statement=ast.unparse(n))
                   for n in ast.walk(module) if isinstance(n, (ast.Import, ast.ImportFrom))]
        assert (key == 'a856' and len(imports) == 1) or not imports
        rows[key] = dict(path=relative, source_sha256=sha(path), definitions=nodes,
                         exported_names=sorted(exports), external_bindings=external,
                         module_view_source_targets=module_aliases, object_alias_source_targets=aliases,
                         parameter_bindings=DATA.get(key, {}), original_constant_recipes=[dict(names=sorted(targets(n)), AST_sha256=sig(n), line=n.lineno) for n in assignments],
                         original_binding_statement_provenance=provenance, retained_local_imports=imports)
        edges[key] = set(module_aliases.values()) | {v[0] for v in aliases.values()}
    for key, row in rows.items():
        for module, export in row['object_alias_source_targets'].values():
            assert export in rows[module]['exported_names']
        assert edges[key] <= set(rows)
    # Validate first-hop source module attributes; local base=law.base aliases
    # and instance attributes remain explicitly outside this source-name proof.
    for key, (relative, definitions, constants, aliases) in MODULES.items():
        tree = ast.parse((R / relative).read_text())
        body = [n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in definitions]
        uses = set()
        for n in body:
            for a in ast.walk(n):
                if isinstance(a, ast.Attribute) and isinstance(a.value, ast.Name) and a.value.id in aliases:
                    uses.add((a.value.id, a.attr))
        for root, attr in uses:
            target = aliases[root]
            # A module view can expose its original aliased submodule too.
            assert attr in set(rows[target]['exported_names']) | set(MODULES[target][3]), ('UNKNOWN_MODULE_ATTRIBUTE', key, root, attr)
        rows[key]['source_first_hop_module_attributes'] = sorted([list(x) for x in uses])
    todo = set(rows); order = []
    while todo:
        ready = sorted(k for k in todo if not (edges[k] & todo)); assert ready, 'DECLARED_GRAPH_CYCLE'
        order += ready; todo.difference_update(ready)
    # Retain the original source chain for imported PARAMETERS/law ownership.
    route_files = ['experiments/v1067_causal_replan_brake_reserve/kernel.py',
                   'experiments/v1046_retreat_entry_timed_route/whole_input.py',
                   'experiments/v1044_curvature_speed_prediction/whole_input.py']
    routes = {}
    for relative in route_files:
        tree = ast.parse((R / relative).read_text())
        keep = [n for n in tree.body if targets(n) & {'law', 'forward', 'PARAMETERS', 'initial'} or
                isinstance(n, ast.ImportFrom) and any(a.name == 'PARAMETERS' for a in n.names)]
        assert keep
        routes[relative] = dict(source_sha256=sha(R / relative), recipe_AST_sha256=[sig(n) for n in keep])
    for result in ['EXPLICIT_LINKER_SOFTWARE.json', 'LOCAL_IMPORT_SEAM_SOFTWARE.json']:
        for relative, expected in json.loads((P / result).read_text())['source_SHA256'].items():
            assert sha(R / relative) == expected, 'TESTED_SEAM_CHANGED'
    assert time.monotonic() - start < 120
    v = dict(scope='ORIGINAL_ADAPTER_GLOBAL_NAME_AND_PARAMETER_RECIPE_PLAN_NOT_RUNTIME_IDENTITY',
             created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
             declared_module_order=order, modules=rows, original_parameter_file_SHA256=data,
             kernel_parameter_law_source_chain=routes, global_names_and_declared_module_exports_closed=True,
             source_first_hop_attributes_checked=True, complete_runtime_alias_attribute_MRO_data_identity_proven=False,
             independent_load_instances_not_equated=True, original_classes_functions_or_modules_executed=0,
             numerical_models_Allocator_Predictor_geometry_FFI_Source_plant_replay_audit=0,
             production_execution_authorized=False, formal120_mechanism20_new8_unchanged=True,
             next=['Resolve each real load-site module instance and shared aliases, not just file targets',
                   'Verify nested/local module aliases and original data evaluation before runtime qualification',
                   'Complete Predictor/measured-initializer and geometry source graph',
                   'Fresh boot capacity inventory, Source/remote/once CPU2 owner authority before numerical entry'],
             source_sha256=sha(Path(__file__)), wall_s=time.monotonic() - start)
    raw = json.dumps(v, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    assert len(raw) <= 16384, ('SERIALIZED_CAP', len(raw))
    with out.open('xb') as f: f.write(raw)
    print(json.dumps(dict(global_name_plan_closed=True, modules=len(rows), data_files=len(data), bytes=len(raw), original_execution=0, runtime_qualified=False)))

if __name__ == '__main__':
    main()
