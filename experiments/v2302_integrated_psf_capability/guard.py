import importlib.util
import os
from pathlib import Path
import sys

R = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASE = R / 'experiments/v2271_joined_initializer_recording_driver'
sys.path.insert(0, str(BASE))
spec = importlib.util.spec_from_file_location('V2302_parent_exec_guard', BASE / 'exec_guard.py')
parent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(parent)


class ExecGuard(parent.ExecGuard):
    def __init__(self, root, source, recipes):
        super().__init__(root, source, recipes)
        from experiments.v2302_integrated_psf_capability.join import compile_all
        from experiments.v2302_integrated_psf_capability.peer import client_source
        bodies = compile_all()
        for name, record in bodies.items():
            filename = str(BASE / name)
            self.add_body(name, record['raw'], filename, BASE / name, HERE / ('lifecycle.py' if name=='audit_component.py' else 'join.py'))
        self.add_body('native_client', client_source(),
                      str(HERE / 'peer.py') + ':client',
                      BASE / 'native_client.py', HERE / 'peer.py')

    def pinned(self, path):
        import context
        p=context.safe_path(path)
        raw=p.read_bytes()
        if self.source.get(str(p.relative_to(R)))!=parent.sha(raw):
            raise ValueError('SOURCE_SHA_CHANGED')
        return p,raw

    def add_body(self, role, raw, filename, origin, transform):
        _, original = self.pinned(origin)
        _, transformation = self.pinned(transform)
        code = compile(raw, filename, 'exec', dont_inherit=True)
        digest = parent.code_sha(code)
        if digest in self.derived:
            raise ValueError('DUPLICATE_DERIVED_BODY')
        self.derived[digest] = dict(
            role='V2302_' + role, filename=filename,
            code_sha256=digest, origin=str(origin.relative_to(R)),
            origin_sha256=parent.sha(original),
            transform_source=str(transform.relative_to(R)),
            transform_source_sha256=parent.sha(transformation))


def install(context, authority, window, source):
    if context.ACTIVE_EXEC_GUARD is not None or os.sched_getaffinity(0) != {2}:
        raise ValueError('V2302_FRESH_OWNER_LEASE_REQUIRED')
    if not authority.get('runtime_exec_binding_admitted'):
        raise ValueError('RUNTIME_EXEC_NOT_ADMITTED')
    path = context.SOURCE / 'DERIVED_CODE_RECIPES.json'
    record = context.frozen(path, source)
    if (record['implementation_cache_tag'] != sys.implementation.cache_tag
            or record['compile_optimize'] != sys.flags.optimize):
        raise ValueError('INTERPRETER_RECIPE_MISMATCH')
    guard = ExecGuard(R, source, record)

    def admitted(actual_source, actual_recipes):
        checked, actual_window, checked_source = context.admission(
            context.read(context.O / 'PILOT_TASK.json'))
        if (checked != authority or actual_window != window
                or checked_source != actual_source or actual_recipes != record):
            raise ValueError('AUTHORITY_CHANGED')
        return 'NEW_SCIENTIFIC_SOURCE_AND_RUNTIME_EXEC_ADMITTED'

    guard.install(admission=admitted)
    context.ACTIVE_EXEC_GUARD = guard
    return guard


def check_external(context, source):
    import hashlib
    import json
    record = context.frozen(context.SOURCE/'EXTERNAL_BINDING.json', source)
    for row in record['package_roots']:
        root = Path(row['root'])
        files = [(str(p.relative_to(root)),p.stat().st_size,
                  hashlib.sha256(p.read_bytes()).hexdigest())
                 for p in sorted(root.rglob('*')) if p.is_file() and not p.is_symlink()]
        raw = json.dumps(files,separators=(',',':')).encode()
        if hashlib.sha256(raw).hexdigest()!=row['tree_sha256']:
            raise ValueError('EXTERNAL_PACKAGE_CHANGED')
    for row in record['resolved_extra_libraries']:
        if hashlib.sha256(Path(row['path']).read_bytes()).hexdigest()!=row['sha256']:
            raise ValueError('EXTERNAL_ELF_CHANGED')
