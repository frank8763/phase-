"""Bind the pinned SCCR-CP controller to the V2907 observation proof."""

import ast
from hashlib import sha256
from types import SimpleNamespace

from experiments.v2907_sccr_direct_pair.observation import ROOT, bind_assembler


CONTROLLER = ROOT / "experiments/v2175_sccr_persistent_controller/controller.py"


def bind_controller(controller_sha256, assembler_sha256):
    """Use the unchanged propose/commit logic with the paired assembler."""
    raw = CONTROLLER.read_bytes()
    if sha256(raw).hexdigest() != controller_sha256:
        raise ValueError("Saved SCCR controller source changed")
    build = bind_assembler(assembler_sha256)
    tree = ast.parse(raw, filename=str(CONTROLLER))
    binding, = [node for node in tree.body if isinstance(node, ast.Assign)
                and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "assembly"]
    original = "load('sccr_cp_complete_observation', R / 'experiments/v2170_sccr_live_source_scope/assemble.py')"
    if ast.unparse(binding.value) != original:
        raise ValueError("Saved SCCR controller assembler binding changed")
    binding.value = ast.copy_location(ast.Name(id="paired_assembler", ctx=ast.Load()), binding.value)
    namespace = {"__file__": str(CONTROLLER), "__name__": "v2907_sccr_cp_controller",
                 "paired_assembler": SimpleNamespace(build=build)}
    exec(compile(tree, str(CONTROLLER), "exec", dont_inherit=True), namespace)
    return namespace["Controller"]
