import os
from pathlib import Path
import sys
import threading
import types
from experiments.manual_four_lane import providers
from experiments.manual_four_lane.filter_client import ClientFactory, reserve_before_model
from experiments.manual_four_lane.sccr_source import bodies
from experiments.v2333_manual_four_cpu.budget import LANES
from experiments.v2334_four_lane_io.entry_support import verify
HERE = Path(__file__).resolve().parent
R = HERE.parents[1]
FILTER = R / 'experiments/v2271_joined_initializer_recording_driver'
SCCR = R / 'experiments/v2176_sccr_common_plant_component'

def require_owner(H, w, *, purpose='normal'):
 import context
 o = context.METHOD
 if o not in LANES or os.sched_getaffinity(0) != {LANES[o]} or Path(context.__file__).absolute() != HERE / 'context.py':
  raise ValueError('NEW_COMMON_OWNER_CONTEXT_CPU_REQUIRED')
 (g, x, b) = context.admission(H, purpose=purpose)
 if b != w or g['assignment'] != H:
  raise ValueError('NEW_COMMON_ASSIGNMENT_OR_SOURCE_CHANGED')
 z = context.ACTIVE_EXEC_GUARD
 if z is None or not z.active or z.source != w or (z.owner != (os.getpid(), threading.get_ident())):
  raise ValueError('NEW_COMMON_ACTIVE_SOURCE_GUARD_REQUIRED')
 verify(context.GLOBAL_LOCK_FDS)
 for p in (Path(__file__).absolute(), HERE / 'providers.py', HERE / 'navigation.py'):
  z.pinned(p)
 return (context, z)

def register_derived_bodies(z, o):
 if z.active or o not in LANES:
  raise ValueError('REGISTER_NEW_BODIES_BEFORE_GUARD_INSTALL')
 if o in ('PSF', 'PCBF'):
  from experiments.manual_four_lane.client_source import body
  z.add_body('manual_full_filter_client', body(), str(HERE / 'client_source.py') + ':client', FILTER / 'native_client.py', HERE / 'client_source.py')
 elif o == 'SCCR':
  for (C, K) in bodies().items():
   z.add_body('manual_recurrent_' + C, K, str(SCCR / C), SCCR / C, HERE / 'sccr_source.py')
 if o in ('PSF', 'PCBF', 'SCCR'):
  from experiments.manual_four_lane.auditor_source import all_bodies
  for (D, K) in all_bodies(o).items():
   z.add_body('manual_scientific_' + D.name, K, str(D), D, HERE / 'auditor_source.py')

def cold_reservations(o, quota):
 if o == 'PRIEST':
  raise ValueError('PRIEST_APPLICABLE_ORIENTATION_SOLVER_NOT_IMPLEMENTED_BEFORE_MODEL')
 if o in ('PSF', 'PCBF'):
  reserve_before_model(quota)
 elif o not in LANES:
  raise ValueError('UNREGISTERED_METHOD')
 from experiments.manual_four_lane.owner_budget import KEY, OWNER_HOLD
 quota.hold(KEY, OWNER_HOLD)

def make_provider(v, f, H, w, I, E, quota):
 (context, z) = require_owner(H, w)
 (o, np) = (context.METHOD, f['q'].np)
 if o in ('PSF', 'PCBF'):
  for C in ('client_source.py', 'filter_client.py', 'peer.py', 'worker.py', 'channel.py'):
   z.pinned(HERE / C)
  build = context.load('manual_fresh_filter_frame', FILTER / 'current_request.py').build
  return providers.Filter(method=o, task=H, source=w, np=np, save=E, build_request=build, client_factory=ClientFactory(quota, I))
 if o == 'PRIEST':
  raise ValueError('PRIEST_APPLICABLE_ORIENTATION_SOLVER_NOT_IMPLEMENTED')
 z.pinned(HERE / 'sccr_source.py')
 c = bodies()
 h = {}

 def scoped_load(C, D):
  D = Path(D).absolute()
  if D.parent == SCCR and D.name in c:
   if D.name not in h:
    K = c[D.name]
    z.pinned(D)
    q = types.ModuleType(C)
    q.__file__ = str(D)
    sys.modules[C] = q
    exec(compile(K, str(D), 'exec', dont_inherit=True), vars(q))
    q.load = scoped_load
    h[D.name] = q
   return h[D.name]
  return context.load(C, D)
 d = context.load('manual_persistent_sccr_controller', SCCR / 'cp_controller.py').Controller(H['run_id'])
 try:
  k = scoped_load('manual_recurrent_sccr_sampler', SCCR / 'union_sampler.py').Sampler(v, np, E, quota, w, I, H, f, d)
 except BaseException:
  d.close()
  raise
 return providers.SCCR(task=H, controller=d, sampler=k, save=E, np=np)

def run(v, f, H, w, I, E, quota, j):
 require_owner(H, w)
 from experiments.manual_four_lane.navigation import run as navigate
 provider = make_provider(v, f, H, w, I, E, quota)
 return navigate(v, f, H, w, I, E, quota, j, provider=provider)

def require_driver_entry():
 import context
 return require_owner(context.read(context.O / 'PILOT_TASK.json'), context.ACTIVE_EXEC_GUARD.source if context.ACTIVE_EXEC_GUARD else {})

def make_quota(r, n, w):
 import context
 (context, z) = require_owner(context.read(context.O / 'PILOT_TASK.json'), w)
 from experiments.v2333_manual_four_cpu.budget import GroupBudget, TASK
 from experiments.v2333_manual_four_cpu.quota import build
 import subprocess
 t = context.frozen(context.SOURCE / 'GROUP_RESERVATION.json', w)
 if t.get('scope') != 'FRESH_ACTUAL_FOUR_LANE_CAPACITY_RESERVATION' or t.get('actual_original702_and5linktext_verified') is not True or t.get('preparation_cap_bytes') != 8388608 or (t.get('shared_metadata_cap_bytes') != 8388608) or (t.get('original_baseline') != 14873092096) or (t.get('boot_id') != Path('/proc/sys/kernel/random/boot_id').read_text().strip()) or (t.get('cpu_by_method') != LANES):
  raise ValueError('NEW_GROUP_FRESH_CENSUS_AND_FIXED_BUDGET_REQUIRED')
 if t.get('charged_before_group', 0) < 15011893248 + 8388608 + 8388608:
  raise ValueError('GROUP_PREPARATION_OR_INHERITED_CREDIT_UNDERCHARGED')
 l = GroupBudget(t['charged_before_group'])
 if Path(r).absolute() != context.O / 'actual':
  raise ValueError('FOREIGN_LANE_QUOTA_OUTPUT')

 def allocated(D):
  return int(subprocess.check_output(['du', '-sx', '-B1', str(D)], text=True, timeout=20).split()[0])
 (s, i) = build(context.METHOD, l, r, measure_own=lambda _: allocated(context.O))
 B = s.prepare_grant.__globals__['base']

 def measure(D, a):
  if Path(D).absolute() != Path(r).absolute() or a != n:
   raise ValueError('QUOTA_OUTPUT_OR_LIMITS_CHANGED')
  J = allocated(context.O)
  return (J, max(l.charged_before_group + 3 * TASK + J, allocated(R / 'runs')))
 B.measure = measure
 from experiments.v2302_integrated_psf_capability.capacity import NORMAL_POOL, RESERVED_KEYS
 from experiments.manual_four_lane.owner_budget import OWNER_HOLD

 class Quota(s):

  def __init__(F, *A, **m):
   super().__init__(*A, **m)
   if n['maximum_actual_native'] != 60000:
    raise ValueError('ORIGINAL60000_NATIVE_CEILING_REQUIRED')
   F.normal_debited = 0

  def charge_write(F, D, G):
   e = bool(F.spending.intersection(RESERVED_KEYS))
   if not e and (G < 0 or F.normal_debited + G > NORMAL_POOL - OWNER_HOLD):
    raise ValueError('ORIGINAL80MIB_OTHER_IO_POOL_EXHAUSTED')
   super().charge_write(D, G)
   if not e:
    F.normal_debited += G
 if 'quota' in sys.modules:
  raise ValueError('STALE_LEGACY_QUOTA_ALIAS')
 y = types.ModuleType('quota')
 y.__file__ = str(Path(__file__).absolute())
 (y.base, y.EvidenceQuota) = (B, Quota)
 sys.modules['quota'] = y
 return Quota(r, n)

def reserve_independent_audit(quota):
 require_driver_entry()
 from experiments.v2279_joined_independent_auditor_binding.joined import reserve_cold
 reserve_cold(quota)

def physical_binding(r):
 require_driver_entry()
 import context
 f = context.load('manual_original_physical_binding', FILTER / 'physical_binding.py')
 return f.physical_binding(r)

def independent_audit(H, u, w, *, predictive_arrays, quota, save_byte_proof):
 (context, z) = require_owner(H, w, purpose='independent_audit')
 q = context.load('manual_original_byte_and_scientific_auditor', R / 'experiments/v2279_joined_independent_auditor_binding/joined.py')
 return q.audit(H, u, w, predictive_arrays=predictive_arrays, quota=quota, save_byte_proof=save_byte_proof, global_lock_fds=context.GLOBAL_LOCK_FDS)
