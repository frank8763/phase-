# SCCR single fixed-input original query V1751

{
  "passed": false,
  "closed": true,
  "scope": "SYNTHETIC_FIXED_INPUT_GEOMETRIC_CORE_QUERY",
  "models": 0,
  "analytical_native": 0,
  "physical_native": 0,
  "replay_native": 0,
  "original_SCCR_query_attempts": null,
  "original_SCCR_query_returns": 0,
  "whole_navigation_passed": null,
  "real_measured_receipt": false,
  "first_error": "AssertionError('SCCR_UNAUTHORIZED_IMPORT:ctypes')",
  "traceback": "Traceback (most recent call last):\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1751_sccr_original_query/target.py\", line 44, in main\n    answer=query.run(payload,source)\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1749_sccr_public_interface/query.py\", line 10, in run\n    import numpy as np\n  File \"/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/site-packages/numpy/__init__.py\", line 114, in <module>\n    from numpy.__config__ import show_config\n  File \"/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/site-packages/numpy/__config__.py\", line 4, in <module>\n    from numpy._core._multiarray_umath import (\n  File \"/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/site-packages/numpy/_core/__init__.py\", line 100, in <module>\n    from . import _internal\n  File \"/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/site-packages/numpy/_core/_internal.py\", line 17, in <module>\n    import ctypes\n  File \"<frozen importlib._bootstrap>\", line 1027, in _find_and_load\n  File \"<frozen importlib._bootstrap>\", line 1002, in _find_and_load_unlocked\n  File \"<frozen importlib._bootstrap>\", line 945, in _find_spec\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1751_sccr_original_query/target.py\", line 10, in find_spec\n    if name.split('.')[0] in {'mujoco','torch','OpenGL','jax','rclpy','kernel','factory','vehicle','route_tools','ctypes'} or (mode=='source' and name.split('.')[0]=='numpy'):raise AssertionError('SCCR_UNAUTHORIZED_IMPORT:'+name)\nAssertionError: SCCR_UNAUTHORIZED_IMPORT:ctypes\n",
  "wall_s": 2.1629525929893134
}

Artificial software fixture only: not measured data, navigation, independent task or benchmark score. Original geometric core and parameters unchanged. No plant/model/physics/replay/SAC. No retry or successor; all original result and failure evidence retained. Source and runtime remote recovery are separate; late closure/barrier metadata outside archives.
