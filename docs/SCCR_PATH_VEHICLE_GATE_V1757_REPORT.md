# SCCR saved synthetic path vehicle envelope V1757

{
  "passed": false,
  "closed": true,
  "models": 0,
  "analytical_native": 0,
  "physical_native": 0,
  "replay_native": 0,
  "original_SCCR_query_attempts": 0,
  "original_SCCR_query_returns": 0,
  "path_gate_attempts": 1,
  "path_gate_returns": 1,
  "whole_navigation_passed": null,
  "real_measured_receipt": false,
  "scope": "SAMPLED_SYNTHETIC_PATH_REQUEST_GATE",
  "path_mapping_wall_s": 0.0004879869957221672,
  "geometry_samples": 116,
  "mapped_samples_before_first_refusal": 1,
  "sampled_max_abs_center_steering_rad": 1.4102882717934118,
  "original_center_cap_rad": 0.42722137342572125,
  "first_refusal": {
    "vertex": 2,
    "error": "AssertionError('RAW_SVG_STEERING_OUTSIDE_PHASE_CAP')",
    "raw_center_steering_rad": -1.4102881221580068,
    "original_cap_rad": 0.42722137342572125
  },
  "original_bridge_used": true,
  "physical_admission": false,
  "continuous_path_feasibility_unknown": true,
  "no_tracking_controller_defined": true,
  "wall_s": 2.090088687997195
}

Previously generated artificial SCCR path fixture only: sampled discrete curvature to original Phase body request gate, no original planner rerun, no plant/model/physics/replay/SAC. No measured data, navigation or benchmark score. Original request bridge unchanged; no clipping/smoothing or task alteration. No retry or successor; all original result and failure evidence retained. Source and runtime remote recovery are separate; late closure/barrier metadata outside archives.
