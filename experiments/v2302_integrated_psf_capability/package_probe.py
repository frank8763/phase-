import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
import time
R = Path(__file__).resolve().parents[2]

def main():
 if os.sched_getaffinity(0) != {2}:
  raise ValueError('PACKAGE_PROBE_CPU2_REQUIRED')
 locks = []
 for name in ('runs/v648_static_unknown/execution.lock', 'runs/v1643_formal_parent_metadata/OWNER.lock'):
  stream = (R / name).open()
  fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
  locks.append(stream)
 started = time.monotonic()
 opened_models = []

 def no_original_model_files(event, args):
  if event == 'open' and args and isinstance(args[0], (str, bytes)):
   name = os.fsdecode(args[0])
   if name.endswith('.mjb') or name == str(R / 'current/runner.py'):
    opened_models.append(name)
    raise ValueError('PACKAGE_PROBE_FORBIDS_ORIGINAL_MODEL_AND_RUNNER')
 sys.addaudithook(no_original_model_files)
 before = set(sys.modules)
 sys.path.insert(0, str(R / 'runs/v1491_priest_dependency_target/site'))
 import numpy as np
 import mujoco as mj
 import scipy
 from scipy.optimize import minimize
 assert mj.mj_version() == 3009000 and mj.__version__ == '3.9.0'
 assert np.__version__ == '2.2.6' and np.dtype('<f8').itemsize == 8
 assert callable(minimize)
 constructors = {n: type(getattr(mj.MjModel, n)).__name__ for n in ('from_binary_path', 'from_xml_path', 'from_xml_string')}
 assert all((v == 'builtin_function_or_method' for v in constructors.values()))
 callbacks = {}
 for name in ('get_mjcb_control', 'get_mjcb_passive', 'get_mjcb_sensor', 'get_mjcb_act_dyn', 'get_mjcb_act_gain', 'get_mjcb_act_bias'):
  callbacks[name] = getattr(mj, name)() is None
 assert all(callbacks.values())
 assert not opened_models and 'torch' not in sys.modules and ('jax' not in sys.modules)
 modules = {}
 for name in sorted(set(sys.modules) - before):
  module = sys.modules[name]
  origin = getattr(module, '__file__', None)
  if origin and (not name.startswith('_frozen_importlib')):
   p = Path(origin)
   if p.is_file():
    modules[name] = dict(path=str(p), sha256=hashlib.sha256(p.read_bytes()).hexdigest())
 answer = dict(scope='V2302_ACTUAL_READONLY_PACKAGE_ABI_PREREQUISITE', passed=True, source_qualification=False, models=0, model_constructor_calls=0, native=0, replay=0, audit=0, renderer_actor_or_optimizer_calls=0, numpy=np.__version__, mujoco=mj.__version__, mujoco_abi=mj.mj_version(), scipy=scipy.__version__, constructors=constructors, callbacks_all_none=callbacks, python=sys.version, cache_tag=sys.implementation.cache_tag, numerical_module_imports_only=True, imported_modules=modules, MUJOCO_GL=os.environ.get('MUJOCO_GL'), LD_LIBRARY_PATH=os.environ.get('LD_LIBRARY_PATH'), wall_s=time.monotonic() - started)
 print(json.dumps(answer, separators=(',', ':')), flush=True)

def blueprint():
 if os.sched_getaffinity(0) not in ({0}, {5}):
  raise ValueError('METADATA_LANE')
 old = R / 'runs/v2137_psf_progress_control/components/PSF'
 a = (old / 'PILOT_TASK.json').read_bytes()
 b = (old / 'LIMITS_DRAFT.json').read_bytes()
 t = json.loads(a)
 l = json.loads(b)
 source = R / 'runs/v2302_integrated_psf_capability'
 if source.exists():
  raise ValueError('SOURCE_EXISTS')
 rid = 'psf_500_normal_complete_stop'
 out = source / 'assignments/PSF' / rid
 t.update(run_root=str(out), output=str(out / 'actual'), run_id=rid, task_id=rid, maximum_control_native=500, maximum_current_native_queries=100, maximum_plans=1, native_limit=2900, stop_native=2200, initializer='CANONICAL_NATIVE_ZERO_MJB', formal_common_task=False, component_not_navigation=True, speed=0.08, stage='recording_capability_development_only')
 t.pop('minimum_endpoint_progress_m', None)
 l.update(maximum_actual_native=2900, maximum_replay_native=2900)
 return dict(scope='V2305_UNQUALIFIED_METADATA_DRAFT', task=t, limits=l, input_SHA256={'task': hashlib.sha256(a).hexdigest(), 'limits': hashlib.sha256(b).hexdigest()}, missing=['recipes/certificates/snapshot/prerequisites/recovery'], Source_model_native_replay_audit=0, formal48=0)
if __name__ == '__main__':
 print(json.dumps(blueprint(), separators=(',', ':'), allow_nan=False), flush=True)
