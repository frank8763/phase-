"""One 600-second moving-input component attached to the existing four-CPU owner."""
from hashlib import sha256
import json
import os
from pathlib import Path
import selectors
import subprocess
import time

from experiments.manual_four_lane_batch.priest_clock import claim_with_deadlines
from experiments.v2302_integrated_psf_capability.assembly import namespace

R = Path(__file__).resolve().parents[2]


def launch(root, group, children, logs, selector, save, identity):
    owned = root/'qualification/PRIEST'
    path = root/'PRIEST_SOURCE.json'
    frozen = json.loads(path.read_bytes())
    recovered = json.loads((root/'ACTUAL_INPUT_RECOVERY.json').read_bytes())
    grant = json.loads((root/'AUTHORIZATION.json').read_bytes())
    digest = sha256(path.read_bytes()).hexdigest()
    if (grant['priest_component_attempts'] != 1 or frozen['original_vehicle_steps_allowed'] != 0
            or recovered['source_sha256'] != digest or recovered['scope'] != frozen['scope']
            or not recovered['all_actual_Git_block_member_whole_index_SHA']):
        raise ValueError('PRIEST_MOVING_SOURCE_OR_GRANT')
    for name, expected in frozen['files'].items():
        if sha256((R/name).read_bytes()).hexdigest() != expected:
            raise ValueError('PRIEST_MEMBER_CHANGED_BEFORE_CLAIM:'+name)
    from experiments.manual_four_lane_batch.priest_kernel_receipt import receipt_fields
    kernel_receipt = receipt_fields(frozen)
    owned.mkdir(parents=True, exist_ok=False)
    out = owned/'actual'
    out.mkdir()
    boot = identity(os.getpid())['boot_id']
    def claim(deadlines):
        approval = dict(deadlines, scope=frozen['scope'], boot_id=boot, source_sha256=digest,
                        **kernel_receipt,
                        maximum_author_calls=1, maximum_projection_calls=1, models_authorized=False,
                        original_vehicle_steps_allowed=0)
        save(owned/'APPROVAL.json', approval)
        save(owned/'ONCE.json', dict(boot_id=boot, method='PRIEST', attempts=1,
                                    started_unix=time.time(),source_sha256=digest,original_vehicle_steps_allowed=0))
    deadlines = claim_with_deadlines(frozen, grant, claim)
    endpoint = group.endpoint('PRIEST')
    program = R/'experiments/manual_four_lane_batch/priest_moving_qualification.py'
    cmd = ['taskset','-c','3','nice','-n','19',*namespace(R, program, out), str(root)]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='', MUJOCO_GL='osmesa',
               OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
               NUMEXPR_NUM_THREADS='1', JAX_PLATFORM_NAME='cpu', JAX_ENABLE_X64='1')
    process = subprocess.Popen(cmd, cwd=R, env=env, stdin=endpoint, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, start_new_session=True)
    row = dict(process=process, own=owned, bytes=0, deadline=deadlines['hard_stop_monotonic'],
               console_cap_hit=False)
    children['PRIEST'] = row
    row['identity'] = identity(process.pid)
    save(owned/'OWNED_CHILD.json', row['identity'])
    logs['PRIEST'] = (owned/'OWNER_CONSOLE.bin').open('xb')
    selector.register(process.stdout,selectors.EVENT_READ,'PRIEST')
    group.attach('PRIEST',process)
