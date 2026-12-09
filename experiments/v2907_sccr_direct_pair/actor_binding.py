"""Bind the frozen SCCR weights and inference code to a V2907 arm."""

import ast
from contextlib import contextmanager
from hashlib import sha256
import importlib.abc
import importlib.machinery
import io
import json
import os
from pathlib import Path
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[2]
ACTOR = ROOT / "experiments/v2165_sccr_dual_actor_component/actors.py"
POLICY = ROOT / "experiments/v2176_sccr_common_plant_component/policy.py"
ENVIRONMENT = ROOT / "runs/v2165_sccr_dual_actor_component"
ENVIRONMENT_RECEIPTS = (
    "ENVIRONMENT_READINESS.json", "ENVIRONMENT_LAZY_DEPENDENCIES.json", "LAZY_IMPORT_READINESS.json",
)


def hash_file(path):
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verified_bytes(path, files):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != files.get(str(path.relative_to(ROOT))):
        raise ValueError(f"Frozen SCCR source or receipt changed: {path.name}")
    return raw


def bind_frozen_actor(files, authorize_arm, *, forward_limit):
    """Retain the frozen architecture, weight loader and action arithmetic."""
    if type(forward_limit) is not int or forward_limit < 1:
        raise ValueError("SCCR inference requires the registered per-arm call limit")
    files = dict(files)
    tree = ast.parse(verified_bytes(ACTOR, files), filename=str(ACTOR))
    specs, = [node for node in tree.body if isinstance(node, ast.Assign)
              and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "SPECS"]
    specifications = ast.literal_eval(specs.value)
    if set(specifications) != {107, 186} or any(files.get(path) != digest for path, digest in specifications.values()):
        raise ValueError("The V2907 source binding does not include both frozen SCCR checkpoints")
    actor, = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "FrozenActor"]
    count_guard, = [node for node in ast.walk(actor) if isinstance(node, ast.Compare)
                    and ast.unparse(node) == "self.calls < 3"]
    # The old component used three saved receipts. The arm supplies its own limit.
    count_guard.comparators[0] = ast.copy_location(ast.Name(id="forward_limit", ctx=ast.Load()),
                                                   count_guard.comparators[0])

    def authority():
        if (os.sched_getaffinity(0) != {2} or os.environ.get("PHASE_REPO") != str(ROOT)
                or os.environ.get("CUDA_VISIBLE_DEVICES") != ""):
            raise ValueError("Frozen SCCR loading requires the isolated Phase CPU2 arm")
        admission = authorize_arm()
        if not admission:
            raise ValueError("Frozen SCCR loading lacks the vehicle arm admission")
        return admission, files

    namespace = {"__name__": "v2907_frozen_sccr_actor", "R": ROOT, "sha": hash_file, "authority": authority,
                 "forward_limit": forward_limit, "io": io, "json": json, "zipfile": zipfile}
    exec(compile(ast.Module(body=[specs, actor], type_ignores=[]), str(ACTOR), "exec"), namespace)
    return namespace["FrozenActor"]


@contextmanager
def pinned_actor_imports(files):
    """Reuse the Phase import checks for the installed frozen inference libraries."""
    receipts = {ENVIRONMENT / name: json.loads(verified_bytes(ENVIRONMENT / name, files))
                for name in ENVIRONMENT_RECEIPTS}
    tree = ast.parse(verified_bytes(POLICY, files), filename=str(POLICY))
    finder, = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "PinnedLibraries"]
    namespace = {"__name__": "v2907_sccr_library_pins", "ENV": ENVIRONMENT, "read": receipts.__getitem__,
                 "importlib": importlib, "sha": hash_file, "Path": Path}
    exec(compile(ast.Module(body=[finder], type_ignores=[]), str(POLICY), "exec"), namespace)
    guard = namespace["PinnedLibraries"]()
    sys.meta_path.insert(0, guard)
    try:
        yield guard
    finally:
        sys.meta_path.remove(guard)
