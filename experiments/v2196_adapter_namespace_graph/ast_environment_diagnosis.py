"""Diagnose saved AST witness refusal only; never rerun the closed graph."""
import ast
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[2]
P = R / 'runs/v2152_weekend_research_program'
assert os.sched_getaffinity(0) == {0}
assert sys.version_info[:2] == (3, 12), 'DIAGNOSTIC_PARSER_VERSION_REQUIRED'
closed = json.loads((P / 'ADAPTER_NAMESPACE_GRAPH_CLOSED.json').read_text())
assert closed['no_second_graph_attempt_authorized'] and closed['all_source_file_SHA_match']
old = json.loads((P / 'ORIGINAL_BINDING_GRAPH_DRAFT.json').read_text())
rows = []
for one in old['classes']:
    path = R / one['path']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == one['file_sha256']
    tree = ast.parse(path.read_text())
    node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == one['class_name'])
    current = hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()
    prior = next(n for n in closed['comparison'] if n['path'] == one['path'])
    assert current == one['class_ast_sha256'] and current != prior['actual_AST_SHA']
    rows.append(dict(path=one['path'], original_file_SHA_unchanged=True,
                     Python312_AST_matches_saved_V2194=True, Python310_AST_differs=True))
assert 'type_params' in ast.ClassDef._fields and 'type_params' in ast.FunctionDef._fields
report = dict(
    created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
    scope='PARSER_ENVIRONMENT_DIAGNOSIS_OF_CLOSED_GRAPH_NOT_SECOND_GRAPH_ATTEMPT',
    Python312=sys.version, Python312_executable=sys.executable,
    saved_Python310=closed['python_version'], saved_Python310_executable=closed['python_executable'],
    class_fields=list(ast.ClassDef._fields), function_fields=list(ast.FunctionDef._fields),
    matched_saved_witnesses=len(rows), rows=rows,
    conclusion='All15 source bytes unchanged. V2194 raw AST dumps match Python3.12; graph was attempted under Python3.10. Raw AST SHA is parser-schema-specific, not a cross-version source hash.',
    graph_remains_closed_unqualified=True, graph_reexecutions=0,
    complete_alias_MRO_data_global_graph_qualified=False,
    original_module_class_function_model_Source_physics_execution=0,
    next='Pin parser/runtime/schema metadata in any future new qualification; never overwrite old witnesses or reinterpret this as model/response capability. Do not rerun this closed graph.',
    source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
raw = json.dumps(report, sort_keys=True, separators=(',', ':')).encode() + b'\n'
assert len(raw) <= 8192
out = P / 'AST_PARSER_ENVIRONMENT_DIAGNOSIS.json'; assert not out.exists()
with out.open('xb') as f:
    f.write(raw)
print(json.dumps(dict(source_SHA_unchanged=15, saved_AST_matches_Python312=15,
                      graph_reexecutions=0, original_execution=0, bytes=len(raw))))
