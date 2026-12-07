"""Static loader contract for the four candidate methods."""

import ast
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def text(path):
    return (ROOT / path).read_text()


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def functions(path):
    tree = ast.parse(text(path), path)
    return {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}


def method_sources():
    return {
        "RP-CCR": [
            "experiments/v2669_vertical_rpccr_production_entry/run.py",
            "runs/v2653_staggered_rpccr_production_search/solvers/RPCCR_COMMON_ALLOCATOR_SEARCH.so",
        ],
        "RPP": [
            "experiments/v2282_paired_long_horizon/route_pilot.py",
            "runs/v2286_rpp_plan_retention/libphase_rpp_sync_retained_plan.so",
        ],
        "DWA": [
            "experiments/v2678_prospective_static_four_methods/static_policy.py",
            "experiments/v2644_staggered_signed_native_entry/run.py",
            "experiments/v1676_dwa_bounded_proposal/reference.py",
            "runs/v2294_aligned_curvature/DWA_CONFIG.json",
        ],
        "MPPI": [
            "experiments/v2290_mppi_common_route/run.py",
            "experiments/v2032_mppi_first_common_parallel/native_client.py",
            "experiments/v2032_mppi_first_common_parallel/rng_binding.py",
            "runs/v2281_strong_common_comparison/libphase_mppi_sync_v3.so",
            "runs/v1319_mppi_coherent_sampling/libcoherent.so",
        ],
    }


def verify():
    source = method_sources()
    for method, paths in source.items():
        for path in paths:
            assert (ROOT / path).is_file(), (method, path)
    static_policy = ast.parse(
        text("experiments/v2678_prospective_static_four_methods/static_policy.py"),
        "experiments/v2678_prospective_static_four_methods/static_policy.py",
    )
    call_literals = [
        node.args[-1].value for node in ast.walk(static_policy)
        if isinstance(node, ast.Call) and (
            (isinstance(node.func, ast.Attribute) and node.func.attr == "dwa")
            or (isinstance(node.func, ast.Name) and node.func.id == "dwa")
        ) and node.args and len(node.args) >= 5
        and isinstance(node.args[-1], ast.Constant)
    ]
    assert call_literals == [True], call_literals
    native = text("experiments/v2032_mppi_first_common_parallel/native_client.py")
    assert "LD_PRELOAD" in native and "libcoherent.so" in native
    assert "PHASE_COHERENT_NOISE" in native and "native_worker.py" in native
    assert "--ro-bind" in native and "OMP_NUM_THREADS" in native
    mppi_source = ast.parse(
        text("experiments/v2290_mppi_common_route/run.py"),
        "experiments/v2290_mppi_common_route/run.py",
    )
    assert any(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
               and node.func.attr == "call" for node in ast.walk(mppi_source))
    production = ast.parse(
        text("experiments/v2669_vertical_rpccr_production_entry/run.py"),
        "experiments/v2669_vertical_rpccr_production_entry/run.py",
    )
    assert any(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
               and node.func.attr == "CDLL" for node in ast.walk(production))
    return {
        "source_paths": source,
        "source_sha256": {path: sha(path) for paths in source.values() for path in paths},
        "dwa_historical_signed_literal": True,
        "dwa_required_new_forward_adapter": True,
        "mppi_required_loader_contract": {
            "coherent_preload": True, "native_worker": True, "ro_bind": True,
            "seed_binding_module": True,
        },
        "rpccr_ctypes_loader": True,
        "rpp_bridge_loader": True,
        "vehicle_loader_performed": False,
        "native_call_performed": False,
    }


if __name__ == "__main__":
    result = verify()
    path = ROOT / "runs/v2855_confirmation_offline_runtime_adapters/LOADER_CONTRACT.json"
    with path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({
        "methods": len(result["source_paths"]),
        "dwa_forward_adapter_pending": result["dwa_required_new_forward_adapter"],
        "native_loads": 0,
    }))
