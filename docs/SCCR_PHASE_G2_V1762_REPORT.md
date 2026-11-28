# SCCR-PhaseG2 adapted geometric query V1762

{
  "passed": false,
  "closed": true,
  "models": 0,
  "analytical_native": 0,
  "physical_native": 0,
  "replay_native": 0,
  "full_original_SCCR_method_calls": 0,
  "adapted_query_attempts": 1,
  "adapted_query_returns": 1,
  "whole_navigation_passed": null,
  "real_measured_receipt": false,
  "method_identity": "SCCR-PhaseG2-v1762",
  "candidate_found": false,
  "candidate_evaluations": 648,
  "new_geometric_feasible": 35,
  "new_phase_feasible": 0,
  "selected_phase_gate": null,
  "first_method_refusal": "NO_PHASE_ADMISSIBLE_CANDIDATE_IN_REGISTERED_FINITE_SEARCH",
  "adapted_search_wall_s": 2.24961306899786,
  "baseline_reused_not_rerun": {
    "candidate_found": true,
    "candidate_count": 648,
    "core_wall_s": 2.1223552279989235,
    "path_phase_gate_refused": true
  },
  "scope": "SYNTHETIC_ONE_QUERY_ADAPTED_GEOMETRIC_COMPONENT_NOT_NAVIGATION",
  "internal_numerical_work_unknown": true,
  "numpy_dependency_bootstrap": {
    "numpy_import_returned": true,
    "numpy_import_wall_s": 0.030270247007138096,
    "ctypes_process_handle_loads": 1,
    "ctypes_audit_events": [
      {
        "event": "ctypes.dlopen",
        "phase": "NUMPY_IMPORT",
        "caller": "/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/ctypes/__init__.py",
        "process_handle_only": true,
        "allowed": true
      }
    ],
    "resident_identities": {
      "numpy": {
        "path": "/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/site-packages/numpy/__init__.py",
        "sha256": "6ae17b070c0f70a8e3cad89a510a256942e5a1f37ea5feb120cec167ed2a6236"
      },
      "numpy._core._internal": {
        "path": "/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/site-packages/numpy/_core/_internal.py",
        "sha256": "07cb7a9b1bda0e8bb113e08e474d74bf8fcf507373385f261e015ab513e52569"
      },
      "ctypes": {
        "path": "/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/ctypes/__init__.py",
        "sha256": "9b99fa34cb2c454490337a62a9d91f5828c1a4f1ac22d94d94fffea34a2d612e"
      },
      "_ctypes": {
        "path": "/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/lib-dynload/_ctypes.cpython-310-x86_64-linux-gnu.so",
        "sha256": "00142af3d4a67d65abe43ed62e2737d3589ab728e2c9ce2433840ea8e0bdc683"
      }
    },
    "arbitrary_library_or_symbol_admission": false,
    "internal_numpy_native_calls_unknown": true,
    "ctypes_audit_not_a_complete_native_call_counter": true,
    "external_dependency_file_count": 516,
    "external_environment_not_archived_by_pin_JSON": true
  },
  "wall_s": 2.877089932997478
}

Artificial software fixture only: not measured data, navigation or benchmark score. Separately named SCCR-PhaseG2 changes the curve generator and extends feasibility checks; original search/evaluation/spline-sampler function bodies and candidate bounds/scoring remain unchanged.0plant/model/physics/replay/SAC. Original SCCR data not rerun. No retry or successor; all original result and failure evidence retained. Source and runtime remote recovery are separate; late closure/barrier metadata outside archives.
