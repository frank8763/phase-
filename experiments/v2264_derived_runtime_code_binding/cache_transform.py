"""Exact AST copy of the original cache-only transformer, software only."""
import ast
class CacheOnly(ast.NodeTransformer):
    rebound = removed = refused = 0

    def visit_Assign(self, node):
        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and (node.targets[0].id == 'cache'):
            self.rebound += 1
            node.value = ast.Name(id='_registered_current_cache', ctx=ast.Load())
        return node

    def visit_Expr(self, node):
        if isinstance(node.value, ast.Call) and ast.unparse(node.value.func) == 'cache.mkdir':
            self.removed += 1
            return None
        return node

    def visit_If(self, node):
        assert ast.unparse(node.test) in {'not target.is_file()', 'not target.exists()'}, 'UNEXPECTED_LIBRARY_CONDITIONAL'
        self.refused += 1
        return ast.If(test=node.test, body=[ast.Raise(exc=ast.Call(func=ast.Name(id='AssertionError', ctx=ast.Load()), args=[ast.Constant('REGISTERED_BINARY_MISSING_NO_COMPILER')], keywords=[]), cause=None)], orelse=[])
