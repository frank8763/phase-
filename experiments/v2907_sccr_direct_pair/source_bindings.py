"""Collect the inherited and new V2907 source bytes before physical admission."""

import json
import os
from pathlib import Path

from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2907_sccr_direct_pair.actor_binding import hash_file
from experiments.v2907_sccr_direct_pair.registered_inputs import RegisteredInputs


ROOT = inputs.ROOT
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs" / HERE.name
HELDOUT = ROOT / "runs/v2905_confirmation_heldout"
ACTOR_ENV = "runs/v2165_sccr_dual_actor_component"
PARENT = ROOT / "runs/v2176_sccr_common_plant_component/SOURCE_FREEZE.json"
ANALYSIS_REHEARSAL = "runs/v2856_confirmation_analysis_dry_run/CHECKPOINT.json"
ANALYSIS_SOURCE = "experiments/v2856_confirmation_analysis_dry_run/analysis.py"
SCCR = (
    "experiments/v2164_sccr_measured_union_sensor/union.py",
    "experiments/v2165_sccr_dual_actor_component/actors.py",
    "experiments/v2170_sccr_live_source_scope/private_snapshot.py",
    "experiments/v2170_sccr_live_source_scope/union_features.py",
    "experiments/v2171_sccr_control_contract_readout/study.py",
    "experiments/v2173_sccr_inner_control_readout/readout.py",
    "experiments/v2174_shared_virtual_command_domain/domain.py",
    "experiments/v2175_sccr_persistent_controller/controller.py",
    "experiments/v2176_sccr_common_plant_component/assemble.py",
    "experiments/v2176_sccr_common_plant_component/policy.py",
    f"{ACTOR_ENV}/ENVIRONMENT_READINESS.json",
    f"{ACTOR_ENV}/ENVIRONMENT_LAZY_DEPENDENCIES.json",
    f"{ACTOR_ENV}/LAZY_IMPORT_READINESS.json",
)
TRAINING = "runtime/mk-mini/training"
ORIGINAL_SCCR = (
    "envs/mkmini_indoor_room_astar_sac_env.py",
    "envs/mkmini_real_indoor_phase3_depth_astar_sac_env.py",
    "envs/mkmini_real_indoor_phase5_wheel_astar_sac_env.py",
    "envs/mkmini_real_indoor_phase5_wheel_safe_astar_sac_env.py",
    "envs/mkmini_real_indoor_phase5_wheel_residual_safe_astar_sac_env.py",
    "envs/mkmini_real_indoor_phase5_wheel_corner_residual_safe_env.py",
    "final_envs/mkmini_real_indoor_phase5_wheel_fast_corner_env_final_diff.py",
    "phase6_clean/envs/mkmini_phase6_lidar_camera_astar_sac_env.py",
    "phase6_clean/envs/sensor_utils.py",
    "phase7_camera_depth/envs/mkmini_phase7_depth_camera_aux_env.py",
    "phase7_camera_depth/envs/camera_depth_utils.py",
    "phase7_residual_camera_aux/envs/mkmini_phase7_residual_camera_aux_env.py",
    "phase9_static_no_dynamic/envs/mkmini_phase9_static_no_dynamic_env.py",
    "phase14_lidar_depth_nav/envs/mkmini_phase14_phase9_yawsync_fast_nav_env.py",
    "phase14_lidar_depth_nav/envs/phase14_sensor_utils.py",
    "phase17_fusion_safety_sac_nav/envs/mkmini_phase17b_safety_shield_env.py",
    "phase17_fusion_safety_sac_nav/envs/mkmini_phase17c_lidar_camera_fusion_env.py",
    "phase21_risk_switch_fusion_sac/envs/mkmini_phase21_v2_corridor_detect_control_failed.py",
)
STATIONARY_TRANSITION = "experiments/manual_four_lane/sccr_stop_transition.py"


def merge(pins, incoming):
    for path, expected in incoming.items():
        if path in pins and pins[path] != expected:
            raise ValueError(f"Conflicting Phase source bindings for {path}")
        pins[path] = expected


def inherited(path):
    data = inputs.read(path)
    if "inherit_freeze_path" not in data:
        return data["files"]
    parent = ROOT / data["inherit_freeze_path"]
    if hash_file(parent) != data["inherit_freeze_sha256"]:
        raise ValueError("The inherited SCCR source manifest changed")
    ancestor = inherited(parent)
    merge(ancestor, data["files"])
    return ancestor


def collect():
    RegisteredInputs()
    parent = inputs.read(HELDOUT / "SOURCE_READBACK.json")["files"]
    ancestry = inherited(PARENT)
    weights = inputs.read(OUT / "FROZEN_ACTOR_CHECK.json")["weights_sha256"]
    needed = (*SCCR, *(f"{TRAINING}/{name}" for name in ORIGINAL_SCCR), *weights)
    original = {name: ancestry[name] for name in needed}
    rehearsal = inputs.read(ROOT / ANALYSIS_REHEARSAL)
    if rehearsal["status"] != "FROZEN_ANALYSIS_DRY_RUN_PASSED":
        raise ValueError("The layout-paired analysis lacks its frozen V2856 rehearsal")
    original[ANALYSIS_SOURCE] = rehearsal["bound_inputs_and_source_sha256"][ANALYSIS_SOURCE]
    original[ANALYSIS_REHEARSAL] = hash_file(ROOT / ANALYSIS_REHEARSAL)
    stationary = inputs.read(OUT / "SCCR_SOURCE_AST_CHECK.json")
    original[STATIONARY_TRANSITION] = next(row["sha256"] for row in stationary["rows"]
                                           if row["path"] == STATIONARY_TRANSITION)
    files = dict(parent)
    merge(files, original)
    merge(files, weights)
    prepared = ["REGISTRATION.json", "GEOMETRY.json", "REGISTERED_PREPARATION_SOURCE.py.txt",
                "PREPARATION_CHECKPOINT.json", "FROZEN_ACTOR_CHECK.json", "REGISTERED_INPUT_CHECK.json",
                "SCCR_SOURCE_AST_CHECK.json", "CPU_RENDERER_READINESS_CHECK.json"]
    paths = [*sorted(HERE.glob("*.py")), HERE / "PROTOCOL.md", *(OUT / name for name in prepared)]
    own = {str(path.relative_to(ROOT)): hash_file(path) for path in paths}
    merge(files, own)
    return files, sorted(set(original) - set(parent)), sorted(own)


def main():
    assert os.sched_getaffinity(0) == {6}
    files, sccr_delta, pair_delta = collect()
    for name, expected in files.items():
        if hash_file(ROOT / name) != expected:
            raise ValueError(f"Phase source byte mismatch for {name}")
    print(json.dumps({
        "status": "LOCAL_V2907_SOURCE_BINDING_VERIFIED_PENDING_FREEZE",
        "total_members": len(files), "sccr_delta_members": len(sccr_delta), "pair_delta_members": len(pair_delta),
        "required_sccr_and_pair_files": {name: files[name] for name in (*sccr_delta, *pair_delta)},
        "phase_source_readback_sha256": hash_file(HELDOUT / "SOURCE_READBACK.json"),
        "new_vehicle_steps": 0, "heldout_outcomes_read": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
