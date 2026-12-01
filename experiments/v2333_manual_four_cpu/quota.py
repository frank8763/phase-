"""Explicit derivation of the original quota for four fixed CPU/byte lanes.

No original experiment entry is invoked. Source bodies and edits are returned
for the eventual source manifest/exec-guard registration. Creating these
classes is not a model or source-recovery admission.
"""
import hashlib
import os
from pathlib import Path
import types

from experiments.v2333_manual_four_cpu.budget import GroupBudget, LANES, TASK

R = Path(__file__).resolve().parents[2]
ORIGINAL = R / 'experiments/v2151_psf_wrapper_identity_binding'
EXPECTED = {
    'base_quota.py': 'd7c43d78c4b07aa65f9a5254b855329eadd831e4c924515dbb168ae39aeb68b1',
    'granted_quota.py': 'a304a9ef868c9a5f7f344fe9e085c96c07a34ca086567e13c9e8b46df79991e2',
}


def replace_once(raw, old, new):
    if raw.count(old) != 1:
        raise ValueError('QUOTA_SOURCE_SEAM_CHANGED')
    return raw.replace(old, new, 1)


def bodies(method, *, task_cap=TASK, global_cap=16*1024**3):
    if method not in LANES:
        raise ValueError('UNREGISTERED_METHOD')
    originals = {}
    for name, digest in EXPECTED.items():
        path = ORIGINAL / name
        if path.is_symlink():
            raise ValueError('QUOTA_SOURCE_ALIAS')
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('QUOTA_SOURCE_CHANGED:' + name)
        originals[name] = raw
    base = replace_once(originals['base_quota.py'],
                        b"limits['storage_limit_bytes']==15*1024**3",
                        ("limits['storage_limit_bytes']==%d" % global_cap).encode())
    if task_cap != TASK:
        base = replace_once(base,b"limits['maximum_task_evidence_bytes']==224*1024**2",
                            ("limits['maximum_task_evidence_bytes']==%d" % task_cap).encode())
    grant = replace_once(originals['granted_quota.py'],
        b"s=importlib.util.spec_from_file_location('v1432_original_held_byte_quota',Path(__file__).with_name('base_quota.py'));base=importlib.util.module_from_spec(s);s.loader.exec_module(base)",
        b"# base is the explicitly supplied source-pinned four-lane quota module")
    grant = replace_once(grant,
                         b'sorted(os.sched_getaffinity(0))==[2]',
                         ('sorted(os.sched_getaffinity(0))==[%d]' % LANES[method]).encode())
    return {'base_quota.py': base, 'granted_quota.py': grant}


def build(method, budget, output, *, measure_own):
    from experiments.manual_dec01_remaining.sccr_budget import SCCRQualificationBudget
    from experiments.manual_four_lane_batch.dual_budget import DualFilterBudget
    from experiments.manual_four_lane_batch.production_capacity import ProductionBudget, RemainingProductionBudget
    if type(budget) not in {GroupBudget, DualFilterBudget, ProductionBudget, SCCRQualificationBudget,
                            RemainingProductionBudget} or not callable(measure_own):
        raise ValueError('GROUP_RESERVATION_AND_REAL_OWN_CENSUS_REQUIRED')
    output = Path(output).absolute()
    if ('..' in output.parts or not output.is_relative_to(R / 'runs')
            or output.is_symlink() or not output.is_dir()
            or output.resolve() != output):
        raise ValueError('EXACT_EXISTING_PHASE_OUTPUT_REQUIRED')
    if method not in LANES or os.sched_getaffinity(0) != {LANES[method]}:
        raise ValueError('QUOTA_WRONG_ACTUAL_CPU')
    reservation = budget.report()
    if method not in reservation['cpu_by_method']:
        raise ValueError('METHOD_NOT_IN_SELECTED_GROUP_RESERVATION')
    raw = bodies(method,task_cap=reservation['each_task_cap'],global_cap=reservation['global_cap'])
    modules = {}
    for name in ('base_quota.py', 'granted_quota.py'):
        module = types.ModuleType('V2333_' + method + '_' + name[:-3])
        module.__file__ = str(Path(__file__).with_name(name))
        if name == 'granted_quota.py':
            module.base = modules['base_quota.py']
        exec(compile(raw[name], module.__file__, 'exec', dont_inherit=True), vars(module))
        modules[name] = module
    base = modules['base_quota.py']
    def measure(path, limits):
        if Path(path).absolute() != output or os.sched_getaffinity(0) != {LANES[method]}:
            raise ValueError('QUOTA_LANE_OR_OUTPUT_CHANGED')
        own = measure_own(output)
        budget.admit_lane(method, own_allocated=own, pending_and_held=0)
        # The original admit() adds pending bytes, all live holds, the error
        # reserve, shared IO and root reserve. Do not add those twice here.
        return own, budget.charged_before_group + reservation['total_task_reservation'] - reservation['each_task_cap'] + own
    base.measure = measure
    return modules['granted_quota.py'].EvidenceQuota, {
        'method': method, 'assigned_cpu': LANES[method],
        'original_sha256': dict(EXPECTED),
        'derived_sha256': {k: hashlib.sha256(v).hexdigest() for k, v in raw.items()},
        'group_reservation': budget.report(), 'runtime_source_admitted': False,
    }
