"""Check whole-source bytes before Python compilation; synthetic execution only."""
import hashlib
import importlib.machinery
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[2]
C = Path(__file__).resolve().parent

class SourceRefused(RuntimeError): pass

class FixtureBoundary:
    def __init__(self, files):
        self.files = dict(files); self.events = []; self.original_exec = None
        self.original_code = None
        assert self.files and set(self.files) <= {str((C / n).relative_to(R)) for n in ['fixture_root.py', 'fixture_child.py']}

    def verify(self, filename):
        path = Path(filename)
        if not path.is_absolute(): path = path.absolute()
        if not path.resolve().is_relative_to(R): return None
        if path.is_symlink() or path.resolve() != path:
            raise SourceRefused('NONCANONICAL_OR_SYMLINK_SOURCE')
        name = str(path.relative_to(R))
        if name not in self.files: raise SourceRefused('UNPINNED_WHOLE_MODULE:' + name)
        raw = path.read_bytes(); actual = hashlib.sha256(raw).hexdigest()
        if actual != self.files[name]: raise SourceRefused('WHOLE_SOURCE_SHA_CHANGED:' + name)
        self.events.append(dict(path=name, sha256=actual)); return raw

    def __enter__(self):
        assert self.original_exec is None
        # Verify pre-existing canonical caches before installing or executing a module.
        for module in tuple(sys.modules.values()):
            filename = getattr(module, '__file__', None)
            if filename and Path(filename).resolve().is_relative_to(C) and Path(filename).name.startswith('fixture_'):
                self.verify(filename)
        self.original_exec = importlib.machinery.SourceFileLoader.exec_module
        self.original_code = importlib.machinery.SourceFileLoader.get_code
        guard = self
        def checked_exec(loader, module):
            guard.verify(loader.path)
            return guard.original_exec(loader, module)
        def checked_code(loader, fullname):
            raw = guard.verify(loader.path)
            if raw is None: return guard.original_code(loader, fullname)
            return compile(raw, loader.path, 'exec', dont_inherit=True)
        importlib.machinery.SourceFileLoader.exec_module = checked_exec
        importlib.machinery.SourceFileLoader.get_code = checked_code
        return self

    def __exit__(self, *error):
        importlib.machinery.SourceFileLoader.exec_module = self.original_exec
        importlib.machinery.SourceFileLoader.get_code = self.original_code
        return False

def production_boundary(*args, **kwargs):
    raise SourceRefused('FULL_CANONICAL_RUNTIME_NOT_SOURCE_REMOTE_OWNER_QUALIFIED')
