"""Move the existing auditors to explicit record access for a future freeze."""

import ast

from experiments.manual_four_lane import audit_console, auditor_source, sccr_source


def audit_body(raw, filename, *, record_name='records'):
    """Redirect only existing logical-path list and existence operations."""
    tree = ast.parse(raw, filename=str(filename))
    changes = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == 'experiments.manual_four_lane.audit_console':
            if [(alias.name, alias.asname) for alias in node.names] == [('audit', 'audit_console')]:
                node.module = 'phase_bound_batch_audit_console'
            elif [(alias.name, alias.asname) for alias in node.names] == [('audit_shared_sensor', None)]:
                node.module = 'phase_bound_batch_audit_console'
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if ast.unparse(node.func) == "__import__('context').metadata().verify_all":
            node.func = ast.Attribute(value=ast.Name(id=record_name, ctx=ast.Load()),
                                      attr='verify_all', ctx=ast.Load())
            changes += 1
            continue
        target = node.func.value
        if node.func.attr == 'glob' and isinstance(target, ast.Name) and target.id == 'out':
            node.func = ast.Attribute(value=ast.Name(id=record_name, ctx=ast.Load()),
                                      attr='glob', ctx=ast.Load())
        elif (node.func.attr == 'exists' and not node.args and not node.keywords
              and isinstance(target, ast.Name)
              and target.id in {'path', 'shadow', 'raw_path', 'proposal_path'}):
            node.args = [target]
            node.func = ast.Attribute(value=ast.Name(id=record_name, ctx=ast.Load()),
                                      attr='exists', ctx=ast.Load())
        else:
            continue
        changes += 1
    if not changes:
        raise ValueError('BATCH_AUDIT_NO_MATCHING_ACCESS_SITES')
    ast.fix_missing_locations(tree)
    value = (ast.unparse(tree) + '\n').encode()
    compile(value, str(filename), 'exec', dont_inherit=True)
    return value, changes


def depth_body(method):
    """Keep exact depth feature math and point reads through one record store."""
    raw = sccr_source.bodies(method)['depth.py']
    tree = ast.parse(raw)
    writes = reads = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if ast.unparse(node.func) == 'self.quota.save_npz':
            if len(node.args) != 3 or node.keywords:
                raise ValueError('BATCH_DEPTH_WRITE_SEAM')
            node.func = ast.Attribute(value=ast.Name(id='records', ctx=ast.Load()),
                                      attr='write_depth', ctx=ast.Load())
            writes += 1
        elif ast.unparse(node.func) == 'np.load':
            if len(node.args) != 1 or node.keywords:
                raise ValueError('BATCH_DEPTH_READ_SEAM')
            node.func = ast.Attribute(value=ast.Name(id='records', ctx=ast.Load()),
                                      attr='load_npz', ctx=ast.Load())
            reads += 1
    if (writes, reads) != (1, 1):
        raise ValueError('BATCH_DEPTH_SINGLE_WRITE_AND_READ_REQUIRED')
    ast.fix_missing_locations(tree)
    value = (ast.unparse(tree) + '\n').encode()
    compile(value, 'depth.py', 'exec', dont_inherit=True)
    return value


def bodies(method):
    """Audit and depth source bodies awaiting exact registration by a new owner."""
    result = {str(p):audit_body(raw, p) for p,raw in auditor_source.all_bodies(method).items()}
    if method in ('PSF', 'PCBF'):
        path = audit_console.__file__
        with open(path, 'rb') as stream:
            result[path] = audit_body(stream.read(), path)
    return result, depth_body(method)
