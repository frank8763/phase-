"""Bind the new preparation inputs and candidate Phase source identities."""

import hashlib
import json
import os
from pathlib import Path

from build import BASE_MAP, HERE, OUT, ROOT, write_json


PREVIOUS = ROOT / "experiments/v2850_independent_confirmation_registration"
PREVIOUS_RUN = ROOT / "runs/v2850_confirmation_registration"
HISTORICAL_SOURCE = ROOT / "runs/v2824_north_offset_dynamic_pair/SOURCE_READBACK.json"
PREPARATION_CLOSURE = ROOT / "runs/phase-v2851-confirmation-preparation-closure2-20261207-transport/REMOTE_CLOSURE.json"
PREVIOUS_LEDGER = ROOT / "runs/v2851_confirmation_preparation_audit/BLIND_LEDGER.json"
METHOD_ENTRIES = {
    "common": (
        "run_phase.sh",
        "tools/isolate.py",
        "experiments/v858_nav2_verified/vehicle.py",
        "experiments/v733_early_low_translation_scan/sensor_model.py",
        "experiments/v2513_heldout_map_native_admission/scene.py",
        "experiments/v2706_north_dynamic_native_zero/scene.py",
        "experiments/v2299_visible_crossing_reference/scene.py",
        "experiments/v2719_north_mid_commitment/run.py",
        "experiments/v2678_prospective_static_four_methods/static_policy.py",
        "experiments/v2671_vertical_equal_long_four_methods/block_policy.py",
        "experiments/v2666_vertical_native_forward_physical/run.py",
        "experiments/v2644_staggered_signed_native_entry/run.py",
        "experiments/v2469_dynamic_native_proposal_binding/run.py",
        "experiments/v2291_comparison_development/drive.py",
    ),
    "RP-CCR": (
        "experiments/v2669_vertical_rpccr_production_entry/run.py",
        "runs/v2653_staggered_rpccr_production_search/solvers/RPCCR_COMMON_ALLOCATOR_SEARCH.so",
    ),
    "RPP": (
        "experiments/v1966_rpp_current_interface/current_map.py",
        "experiments/v1370_overnight_controller_matrix/rpp_default_params.json",
        "runs/v2286_rpp_plan_retention/libphase_rpp_sync_retained_plan.so",
    ),
    "DWA": (
        "experiments/v2294_aligned_curvature/run.py",
        "experiments/v1676_dwa_bounded_proposal/reference.py",
        "runs/v2294_aligned_curvature/DWA_CONFIG.json",
    ),
    "MPPI": (
        "experiments/v2032_mppi_first_common_parallel/current_map.py",
        "experiments/v1344_causal_night_entry/coherent_mppi_causal_params.json",
        "runs/v2281_strong_common_comparison/libphase_mppi_sync_v3.so",
        "runs/v931_deadband_consistent_mppi/install/lib/libphase_deadband_mppi.so",
    ),
}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    assert path.resolve().is_relative_to(ROOT), path
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def verify_previous():
    manifest = read(PREVIOUS / "FREEZE_MANIFEST.json")
    for path, expected in manifest["files"].items():
        assert digest(ROOT / path) == expected, path
    previous = read(PREVIOUS / "ASSIGNMENTS.json")["assignments"]
    assert len(previous) == 96
    verified = read(PREVIOUS_LEDGER)["assignments"]
    assert verified == [dict(row, classification="unexecuted") for row in previous]
    closure_files = read(PREPARATION_CLOSURE)["git_readback"]["files"]
    assert closure_files[str(PREVIOUS_LEDGER.relative_to(ROOT))] == digest(PREVIOUS_LEDGER)
    assert not (PREVIOUS_RUN / "QUEUE.once").exists()
    return len(previous)


def main():
    assert os.sched_getaffinity(0) == {5}
    old_count = verify_previous()
    historical = read(HISTORICAL_SOURCE)["files"]
    candidates = {}
    for method, paths in METHOD_ENTRIES.items():
        candidates[method] = []
        for path in paths:
            local = ROOT / path
            existing_digest = digest(local) if local.is_file() else None
            prior_digest = historical.get(path)
            candidates[method].append({
                "path": path,
                "sha256": existing_digest,
                "V2824_sha256": prior_digest,
                "matches_V2824": existing_digest == prior_digest if prior_digest else None,
            })
    dwa = candidates["DWA"][-1]
    assert dwa["matches_V2824"], dwa["path"]
    write_json(HERE / "SOURCE_BINDINGS.json", {
        "status": "READ_ONLY_CANDIDATE_IDENTITIES_G1_PENDING",
        "historical_source": str(HISTORICAL_SOURCE.relative_to(ROOT)),
        "old_unexecuted_verified": old_count,
        "dwa_old_metadata_path": "experiments/v2294_aligned_curvature/DWA_CONFIG.json",
        "dwa_correct_path": dwa["path"],
        "entries": candidates,
        "pending": [
            "Registered scene adapter supporting the three named rectangle changes and layout-specific actor amplitudes, phases, start-distance regime and either world axis",
            "Per-layout public raster and route/cursor adapter with exact goal and body-to-rear transforms",
            "Shared causal observation and forecast binding in both world orientations, with evaluator-only truth kept outside proposals",
            "All executed Python, parameter, asset, model and native ELF dependencies recorded at the actual consumer and read back from the Phase follow-up branch",
            "Common budget, physical prefix/brake reservation, capture, replay and independent audit glue with sentinels",
        ],
    })
    package_files = [
        HERE / name for name in (
            "PROTOCOL.md", "FAIR_COMPARISON.md", "ANALYSIS_PLAN.json", "CPU_BATCH_PLAN.json",
            "build.py", "freeze.py", "geometry.py", "audit_ledger.py",
            "REGISTRATION.json", "TASKS.json", "ASSIGNMENTS.json", "SOURCE_BINDINGS.json",
        )
    ]
    dependencies = [
        BASE_MAP, HISTORICAL_SOURCE, PREPARATION_CLOSURE, PREVIOUS / "FREEZE_MANIFEST.json",
        PREVIOUS / "ASSIGNMENTS.json", PREVIOUS_LEDGER, OUT / "ENTRY.json",
        ROOT / "experiments/v855_renewal_worker/exact_footprint.py",
        ROOT / "experiments/v2851_confirmation_preparation_audit/prepare.py",
    ]
    write_json(HERE / "FREEZE_MANIFEST.json", {
        "phase": "BEFORE_INPUT_GEOMETRY_AND_METHOD_OUTCOMES",
        "files": {str(path.relative_to(ROOT)): digest(path) for path in package_files + dependencies},
        "vehicle_execution_authorized": False,
    })
    print(json.dumps({
        "frozen_preparation_inputs": len(package_files + dependencies),
        "candidate_source_paths": sum(map(len, candidates.values())),
        "old_unexecuted": old_count,
        "dwa_matches_historical": dwa["matches_V2824"],
    }))


if __name__ == "__main__":
    main()
