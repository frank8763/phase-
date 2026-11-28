"""Canonical source/cache/data verifier. Never loads a module or native library."""
import hashlib
import json
import types
from pathlib import Path, PurePosixPath

R = Path(__file__).resolve().parents[2]

class Refused(RuntimeError): pass

class Domain:
    def __init__(self, files, *, native=(), mounts=None):
        self.files = dict(files); self.native = set(native); self.mounts = dict(mounts or {})
        if not self.native <= set(self.files): raise Refused('UNPINNED_NATIVE_DECLARATION')
        for n, h in self.files.items():
            p = PurePosixPath(n)
            if p.is_absolute() or '..' in p.parts or not n or len(h) != 64 or set(h) - set('0123456789abcdef'):
                raise Refused('NONCANONICAL_MANIFEST')
        for prefix, relative in self.mounts.items():
            if not Path(prefix).is_absolute() or not relative.startswith('runtime/') or '..' in Path(relative).parts:
                raise Refused('NONCANONICAL_PHASE_MOUNT')

    def canonical(self, filename):
        p = Path(filename)
        if not p.is_absolute() or '..' in p.parts: raise Refused('RELATIVE_OR_PARENT_SOURCE_PATH')
        candidates = [(prefix, relative) for prefix, relative in self.mounts.items()
                      if p.is_relative_to(prefix)]
        if p.is_relative_to(R):
            q = p
        elif candidates:
            prefix, relative = max(candidates, key=lambda row: len(row[0]))
            q = R / relative / p.relative_to(prefix)
        else:
            return None
        # Resolve only a canonical repository path, never the old home target.
        if q.resolve() != q or q.is_symlink(): raise Refused('SYMLINK_OR_NONCANONICAL_SOURCE')
        return str(q.relative_to(R))

    def verify(self, filename, *, module=False):
        name = self.canonical(filename)
        if name is None: return None
        if name not in self.files: raise Refused('UNPINNED_CANONICAL_FILE:' + name)
        if module:
            if name.endswith(('.pyc', '.pyo')): raise Refused('SOURCLESS_CANONICAL_MODULE')
            if not name.endswith('.py') and name not in self.native:
                raise Refused('UNDECLARED_CANONICAL_NATIVE:' + name)
        raw = (R / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != self.files[name]: raise Refused('CANONICAL_SHA_CHANGED:' + name)
        return name

    def cache(self, modules):
        canonical = {}; external = []; opaque = []
        for key, module in tuple(modules.items()):
            if module is None: continue
            filename = vars(module).get('__file__') if isinstance(module, types.ModuleType) else None
            if filename is None:
                opaque.append(key); continue
            name = self.verify(filename, module=True)
            if name is None: external.append(key)
            else: canonical[key] = name
        return dict(canonical=canonical, external=sorted(external), opaque_or_builtin=sorted(opaque),
                    external_or_builtin_closure_qualified=False)

    def aliases(self, modules, expected, *, identical=(), distinct=()):
        for name, relative in expected.items():
            module = modules.get(name)
            if not isinstance(module, types.ModuleType): raise Refused('MISSING_MODULE_ALIAS:' + name)
            actual = self.verify(vars(module).get('__file__', ''), module=True)
            if actual != relative: raise Refused('FOREIGN_MODULE_ALIAS:' + name)
        for a, b in identical:
            if modules[a] is not modules[b]: raise Refused('EXPECTED_SHARED_MODULE_OBJECT')
        for a, b in distinct:
            if modules[a] is modules[b]: raise Refused('DISTINCT_LOADS_COLLAPSED')
        return True

    def function(self, obj, *, relative, name, owner=None):
        if not isinstance(obj, types.FunctionType) or obj.__name__ != name:
            raise Refused('FOREIGN_FUNCTION_TYPE_OR_NAME')
        if self.verify(obj.__code__.co_filename, module=True) != relative:
            raise Refused('FOREIGN_FUNCTION_SOURCE')
        if owner is not None and obj.__globals__ is not vars(owner):
            raise Refused('FOREIGN_FUNCTION_GLOBALS')
        return True

    def data(self, relative):
        if not relative.endswith('.json') or relative not in self.files: raise Refused('UNPINNED_JSON_OWNER')
        name = self.verify(str(R / relative))
        path = R / name
        if path.stat().st_size > 2097152: raise Refused('JSON_OWNER_2MIB_CAP')
        return json.loads(path.read_bytes())

def original_runtime(*args, **kwargs):
    raise Refused('ACTUAL_RUNTIME_SOURCE_REMOTE_OWNER_AUTHORITY_NOT_IMPLEMENTED')
