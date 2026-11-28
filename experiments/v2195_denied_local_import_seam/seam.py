"""Preserve dormant imports while refusing resolution; synthetic execution only."""
import ast
import builtins
import hashlib
import symtable
from pathlib import Path

R = Path(__file__).resolve().parents[2]
C = Path(__file__).resolve().parent
FORBIDDEN = {'__import__', '__builtins__', 'eval', 'exec', 'compile', 'open',
             'input', 'globals', 'locals', 'vars', 'getattr', 'setattr', 'delattr',
             'breakpoint', 'help', 'dir', 'type'}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def signature(node):
    return hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()

def _header(expression):
    # Deliberately narrow: no call, attribute lookup or comprehension at definition time.
    assert isinstance(expression, (ast.Constant, ast.Name)), 'EXECUTABLE_HEADER_REFUSED'
    if isinstance(expression, ast.Name):
        assert expression.id not in FORBIDDEN, 'NAMESPACE_ESCAPE_REFUSED'

class Policy(ast.NodeVisitor):
    def __init__(self):
        self.scopes = ['module']
        self.imports = []

    def visit_ClassDef(self, node):
        assert not node.decorator_list and not node.keywords, 'CLASS_HEADER_REFUSED'
        for base in node.bases:
            _header(base)
        self.scopes.append('class')
        for member in node.body:
            assert isinstance(member, (ast.FunctionDef, ast.ClassDef, ast.Pass)) or (
                isinstance(member, ast.Expr) and isinstance(member.value, ast.Constant)
                and isinstance(member.value.value, str)), 'EXECUTABLE_CLASS_BODY_REFUSED'
            self.visit(member)
        self.scopes.pop()

    def visit_FunctionDef(self, node):
        assert not node.decorator_list, 'FUNCTION_DECORATOR_REFUSED'
        headers = list(node.args.defaults) + [v for v in node.args.kw_defaults if v is not None]
        args = node.args.posonlyargs + node.args.args + node.args.kwonlyargs
        args += [a for a in (node.args.vararg, node.args.kwarg) if a is not None]
        headers += [a.annotation for a in args if a.annotation is not None]
        if node.returns is not None:
            headers.append(node.returns)
        for expression in headers:
            _header(expression)
        assert all(a.arg not in FORBIDDEN for a in args), 'RESERVED_ARGUMENT_REFUSED'
        self.scopes.append('function')
        for statement in node.body:
            self.visit(statement)
        self.scopes.pop()

    def visit_AsyncFunctionDef(self, node):
        raise AssertionError('ASYNC_DEFINITION_REFUSED')

    def visit_Import(self, node):
        assert self.scopes[-1] == 'function', 'EAGER_IMPORT_REFUSED'
        assert all((a.asname or a.name.split('.')[0]) not in FORBIDDEN for a in node.names)
        self.imports.append((node.lineno, ast.unparse(node)))

    def visit_ImportFrom(self, node):
        assert self.scopes[-1] == 'function', 'EAGER_IMPORT_REFUSED'
        assert node.level == 0 and all(a.name != '*' and (a.asname or a.name) not in FORBIDDEN for a in node.names), 'IMPORT_FORM_REFUSED'
        self.imports.append((node.lineno, ast.unparse(node)))

    def visit_Name(self, node):
        assert node.id not in FORBIDDEN, 'NAMESPACE_ESCAPE_REFUSED'

    def visit_Attribute(self, node):
        assert not node.attr.startswith('__') or node.attr in {'__init__', '__new__'}, 'ATTRIBUTE_ESCAPE_REFUSED'
        self.generic_visit(node)

def _globals(table):
    names = {s.get_name() for s in table.get_symbols() if s.is_global() and s.is_referenced()}
    for child in table.get_children():
        names.update(_globals(child))
    return names

def prepare(relative, expected_sha256, names):
    p = R / relative
    assert p.resolve().is_relative_to(R) and not p.is_symlink() and sha(p) == expected_sha256, 'SOURCE_CHANGED'
    assert type(names) is list and names and len(names) == len(set(names)) <= 32
    tree = ast.parse(p.read_text(), filename=str(p))
    nodes = [n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in names]
    assert [n.name for n in nodes] == names, 'EXACT_DEFINITION_ORDER_REQUIRED'
    selected = ast.Module(body=nodes, type_ignores=[])
    policy = Policy(); policy.visit(selected)
    required = _globals(symtable.symtable(ast.unparse(selected), str(p), 'exec')) - set(names) - set(dir(builtins))
    return dict(path=relative, source_sha256=expected_sha256, names=names[:],
                required=required, local_imports=policy.imports,
                AST_sha256={n.name: signature(n) for n in nodes},
                code=compile(selected, str(p), 'exec'))

class ImportDenied(RuntimeError):
    pass

def execute_fixture(one, bindings):
    assert (R / one['path']).resolve() == C / 'synthetic.py', 'ORIGINAL_EXECUTION_REFUSED'
    assert sha(R / one['path']) == one['source_sha256'], 'SOURCE_CHANGED'
    assert set(bindings) == one['required'], 'INCOMPLETE_OR_EXTRA_BINDINGS'
    events = []
    def deny_import(name, globals=None, locals=None, fromlist=(), level=0):
        events.append(dict(name=name, fromlist=list(fromlist or ()), level=level))
        raise ImportDenied('IMPORT_DENIED_BEFORE_RESOLUTION:' + name)
    safe = {k: v for k, v in vars(builtins).items() if k not in FORBIDDEN}
    safe['__import__'] = deny_import
    env = dict(bindings, __builtins__=safe, __name__='phase_synthetic_local_import')
    exec(one['code'], env)
    return {name: env[name] for name in one['names']}, events

def execute_original(*args, **kwargs):
    raise RuntimeError('ORIGINAL_RUNTIME_AUTHORITY_NOT_IMPLEMENTED')
