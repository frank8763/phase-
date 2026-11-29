"""Fresh PSF capability context. Unqualified sources always refuse."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

R = Path(__file__).resolve().parents[2]
C = R / 'experiments/v2271_joined_initializer_recording_driver'
NEW = Path(__file__).resolve().parent
SOURCE = R / 'runs/v2302_integrated_psf_capability'
STUDY = SOURCE
METHOD = os.environ.get('PHASE_FILTER_METHOD', '')
if METHOD != 'PSF':
    raise ValueError('V2302_ONLY_REGISTERED_PSF_CAPABILITY')
RID = 'psf_500_normal_complete_stop'
O = SOURCE / 'assignments' / METHOD / RID
OLD = R / 'experiments/v1281_partial_reconnection_fixed24'
PRODUCTION_QUALIFIED = False
ACTIVE_EXEC_GUARD = None
GLOBAL_LOCK_FDS = ()
GATES = ('complete_capture_lifecycle', 'worst_case_capacity', 'model_initializer',
         'full_runtime_source_closure', 'original_replay', 'independent_auditor',
         'remote_source_recovery')


def safe_path(path):
    from experiments.v2302_integrated_psf_capability.entry import source_path
    return source_path(path)


def sha(path):
    return hashlib.sha256(safe_path(path).read_bytes()).hexdigest()


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def metadata():
    name = 'V2302_original_metadata'
    if name not in sys.modules:
        load(name, C / 'metadata_pack.py')
    return sys.modules[name]


def read(path):
    p = safe_path(path)
    raw = metadata().read_bytes(p) if p.stat().st_size == 0 and p.suffix == '.json' else p.read_bytes()
    from experiments.v2302_integrated_psf_capability.capacity import inherit
    return inherit(p,json.loads(raw))


def put(path, value):
    p = safe_path(path)
    if not p.is_relative_to(O):
        raise ValueError('V2302_OWNER_OUTPUT_SCOPE')
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    if len(raw) > 1048576:
        raise ValueError('V2302_METADATA_SIZE')
    tmp = p.with_suffix(p.suffix + '.tmp')
    with tmp.open('wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(p)


def derived(path):
    from experiments.v2302_integrated_psf_capability.join import (
        derived_driver, derived_navigation, derived_auditor)
    selected = {C / 'navigation.py': derived_navigation,
                C / 'audit_component.py': derived_auditor,
                C / 'driver.py': derived_driver}
    return selected[path]() if path in selected else None


def load(name, path):
    p = safe_path(path)
    if ACTIVE_EXEC_GUARD is not None:
        ACTIVE_EXEC_GUARD.pinned(p if p.is_file() else NEW / 'join.py')
    raw = derived(p)
    if raw is None:
        spec = importlib.util.spec_from_file_location(name, p)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    import types
    module = types.ModuleType(name)
    module.__file__ = str(p)
    sys.modules[name] = module
    exec(compile(raw, str(p), 'exec', dont_inherit=True), vars(module))
    return module


def remaining(window):
    if window['boot_id'] != Path('/proc/sys/kernel/random/boot_id').read_text().strip():
        raise ValueError('V2302_WRONG_BOOT')
    return min(window['absolute_deadline_unix'] - time.time(),
               window['hard_stop_monotonic'] - time.monotonic())


def frozen(path, files):
    p = safe_path(path)
    if files.get(str(p.relative_to(R))) != sha(p):
        raise ValueError('V2302_UNFROZEN_RECORD:' + str(p))
    return read(p)


def binding():
    task = read(O / 'PILOT_TASK.json')
    authority = read(O / 'PILOT_ADMISSION.json')
    window = read(O / 'PILOT_WINDOW.json')
    freeze = read(SOURCE / 'SOURCE_FREEZE.json')
    if (authority.get('scope') != 'V2302_REAL_PSF_CAPABILITY'
            or authority.get('models_authorized') is not True
            or authority['assignment'] != task
            or task['run_root'] != str(O) or task['output'] != str(O / 'actual')
            or task['maximum_control_native'] != 500
            or task['stop_native'] != 2200 or task['native_limit'] != 2900
            or task.get('initializer') != 'CANONICAL_NATIVE_ZERO_MJB'
            or task['formal_common_task'] is not False
            or authority['source_freeze_sha256'] != sha(SOURCE / 'SOURCE_FREEZE.json')
            or not (O / 'PILOT_ONCE_CLAIM.json').is_file()
            or remaining(window) <= 1200):
        raise ValueError('V2302_FRESH_ASSIGNMENT_NOT_ADMITTED')
    files = freeze['files']
    from experiments.v2302_integrated_psf_capability.source_evidence import verify_late
    qp=SOURCE/'SOURCE_QUALIFICATION.json';rp=SOURCE/'REMOTE_READY_RECEIPT.json'
    if (sha(qp)!=authority['qualification_sha256']
            or sha(rp)!=authority['ready_receipt_sha256']):
        raise ValueError('V2302_LATE_EVIDENCE_CHANGED')
    qualified=verify_late(qp.read_bytes(),rp.read_bytes(),
        (SOURCE/'SOURCE_FREEZE.json').read_bytes(),freeze['scientific_source_sha256'])
    for proof in qualified['gates'].values():
        name=proof['evidence_path']
        if files.get(name)!=proof['evidence_sha256']or sha(R/name)!=files[name]:
            raise ValueError('V2302_GATE_EVIDENCE_NOT_CORE_BOUND')
    if not all(sha(R / name) == expected for name, expected in files.items()):
        raise ValueError('V2302_FULL_SOURCE_CHANGED')
    return authority, window, files


def admission(task):
    if os.sched_getaffinity(0) != {2} or os.environ.get('PHASE_REPO') != str(R):
        raise ValueError('V2302_ORIGINAL_OWNER_CPU2')
    value = binding()
    if task != value[0]['assignment']:
        raise ValueError('V2302_FOREIGN_TASK')
    return value


def native_authority():
    if os.sched_getaffinity(0) != {6}:
        raise ValueError('V2302_READONLY_PEER_CPU6')
    authority, window, files = binding()
    if os.environ.get('PHASE_OWNER_PEER_DIGEST') != digest(
            {name: sha(O / name) for name in
             ('PILOT_TASK.json', 'PILOT_ADMISSION.json', 'PILOT_WINDOW.json',
              'PILOT_ONCE_CLAIM.json')}):
        raise ValueError('V2302_OWNER_PEER_INPUT_MISMATCH')
    return authority, files


def snapshot_inputs(task):
    import struct
    import zipfile
    from experiments.v2278_independent_saved_state_byte_auditor.reader import (
        FIELDS, exact, file_digest, members, payload)
    root = R / 'runs/v2137_psf_progress_control/components/PSF'
    old = read(root / 'PILOT_TASK.json')
    for key in ('case_id', 'seed', 'phase', 'start_xy', 'goal_xy', 'dynamic'):
        if old[key] != task[key]:
            raise ValueError('SNAPSHOT_DIFFERENT_TASK:' + key)
    complete = read(root / 'COMPLETION.json')
    if not (complete['closed'] and complete['passed']
            and complete['independent_audit']['passed']):
        raise ValueError('SNAPSHOT_ORIGINAL_NOT_QUALIFIED')
    folder = root / 'actual'
    initial = folder / 'INITIAL_FULL_STATE.npz'
    model = folder / 'physics/scene_model.mjb'
    setup = read(folder / 'physics/SETUP.json')
    inputs = {str(p.relative_to(R)): file_digest(p)
              for p in (initial, model)}
    if inputs[str(model.relative_to(R))]['sha256'] != setup['model_sha256']:
        raise ValueError('SNAPSHOT_MODEL_BYTES_CHANGED')
    with zipfile.ZipFile(initial) as z:
        members(z, FIELDS)
        arrays = {}
        for key, shape in FIELDS.items():
            with payload(z, key, shape) as (stream, size):
                arrays[key] = exact(stream, size)
    if struct.unpack('<d', arrays['time'])[0] != 0:
        raise ValueError('SNAPSHOT_NOT_NATIVE_ZERO')
    return dict(inputs=inputs, fields={k: len(v) for k, v in arrays.items()},
                native_zero=True, initializer_selected=False,
                model_constructed=False, runtime_qualified=False)
