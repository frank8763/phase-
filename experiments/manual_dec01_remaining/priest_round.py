"""Freeze and run one real causal PRIEST optimizer exchange on CPU3."""

from hashlib import sha256
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import time

from experiments.manual_dec01_remaining import priest_dynamic, priest_online
from experiments.manual_four_lane.launch_initializer_qualification import identity, save, stop
from experiments.manual_four_lane.publish_initializer_inputs import enc, save as save_bytes
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.manual_four_lane_batch.priest_clock import AUTHOR_SECONDS, claim_with_deadlines
from experiments.manual_native_prediction_verification.publish_closed import publish
from experiments.v1487_priest_optimizer_contract.cpu_source import prepare_cpu_source
from experiments.v2302_integrated_psf_capability.assembly import namespace
from experiments.v2334_four_lane_io.entry_support import Group


REPO = Path(__file__).resolve().parents[2]
ROOT = REPO/'runs/manual_dec01_priest_causal_online_bootstrap'
HERE = Path(__file__).resolve().parent
FORMAL = REPO/'runs/manual_dec01_morning_approval_filters'
EARLIER = REPO/'runs/manual_dec01_sensor_owner'
PREFLIGHT = REPO/'runs/manual_dec01_remaining_readout/PRIEST_SANDBOX_PREFLIGHT.json'
CUTOFF = 1796097600
CLOSE = 1796104800


def read(path):
    return json.loads(path.read_bytes())


def file_sha(path):
    return sha256(path.read_bytes()).hexdigest()


def relative(path):
    return str(path.relative_to(REPO))


def prepare():
    from experiments.manual_dec01_remaining.verify import first_dynamic

    if time.time() >= CUTOFF or ROOT.exists():
        raise ValueError('FRESH_CAUSAL_COMPONENT_WINDOW_REQUIRED')
    frozen_origin = FORMAL/'FROZEN_SOURCE_INPUTS.json.gz'
    retained = read(FORMAL/'CORRECTED_FORMAL_REMOTE_CLOSURE.json')
    if (retained['snapshot_sha256'] != file_sha(frozen_origin)
            or retained['all_actual_Git_block_member_whole_index_SHA'] is not True):
        raise ValueError('PRIEST_FORMAL_ORIGIN_NOT_VERIFIED')
    port = prepare_cpu_source()
    port_identity = {key: port[key] for key in ('author_sha256', 'ported_sha256')}
    message = first_dynamic(load_snapshot(frozen_origin)['files'], port_identity)
    raw = json.dumps(message, allow_nan=False).encode() + b'\n'
    ack = priest_online.frame_ack(message)
    assert sha256(raw).hexdigest() == ack['sha256']
    body_sha = sha256(priest_dynamic.entry_body()).hexdigest()
    preflight = read(PREFLIGHT)
    if (preflight['body_sha256'] != body_sha or preflight['cpu'] != [3]
            or preflight['locks'] != 2 or preflight['optimizer_calls'] or preflight['physical_steps']):
        raise ValueError('PRIEST_EXACT_SANDBOX_PREFLIGHT_REQUIRED')
    ROOT.mkdir()
    wire = ROOT/'CAUSAL_REQUEST_WIRE.json'
    save_bytes(wire, raw)
    authority = ROOT/'AUTHORIZATION.json'
    save(authority, dict(scope=priest_dynamic.SCOPE,
        authority_text='继续推进，补齐 PRIEST 的正式在线控制。完整记录、重放和独审通过才启动正式任务。',
        priest_component_attempts=1, new_vehicle_cutoff_unix=CUTOFF, latest_close_unix=CLOSE,
        qualification_maximum_seconds=AUTHOR_SECONDS, vehicle_steps_allowed=0,
        formal_starts_allowed=False, previous_once_reopened=False))
    previous = EARLIER/'PRIEST_SOURCE.json'
    names = {
        name for name in read(previous)['files']
        if name.startswith(('experiments/', 'tools/', 'runs/v14'))
        and name not in {'experiments/manual_four_lane/owner_budget.py',
                         'experiments/manual_four_lane_batch/qualification.py'}
    }
    names.update(relative(path) for path in (
        authority, wire, previous, FORMAL/'CORRECTED_FORMAL_REMOTE_CLOSURE.json',
        FORMAL/'CORRECTED_FORMAL_RESULT.json', frozen_origin, HERE/'verify.py',
        HERE/'priest_dynamic.py', HERE/'priest_online.py', Path(__file__).resolve(),
        REPO/'experiments/manual_four_lane/channel.py',
        REPO/'experiments/v1288_baseline_interface/contract.py', REPO/'REVIEW_PENDING', PREFLIGHT,
    ))
    files = {name: file_sha(REPO/name) for name in sorted(names)}
    bundle = message['bundle']
    frozen = ROOT/'PRIEST_SOURCE.json'
    save(frozen, dict(scope=priest_dynamic.SCOPE, files=files, wire=relative(wire),
        first_causal_native=message['frame']['current']['native'], origin_release=retained['release_id'],
        request_bundle_sha256=priest_online.digest(bundle),
        entry_body_sha256=body_sha,
        input_sha256=bundle['author']['input_sha256'], request_sha256=bundle['author']['request_sha256'],
        kernel_source_sha256=port['ported_sha256'], original_vehicle_steps_allowed=0,
        author_work_budget_s=AUTHOR_SECONDS))
    return frozen


def publish_source():
    frozen = ROOT/'PRIEST_SOURCE.json'
    selected = [relative(path) for path in (frozen, ROOT/'AUTHORIZATION.json', ROOT/'CAUSAL_REQUEST_WIRE.json',
                HERE/'priest_dynamic.py', HERE/'priest_online.py', HERE/'verify.py', Path(__file__).resolve())]
    proof = publish(root=ROOT.with_name(ROOT.name+'_source_sync'),
        tag='phase-dec01-priest-causal-online-bootstrap-source-20261201', code=selected,
        members=selected+list(read(frozen)['files'].keys()-set(selected)),
        summary=dict(commit_message='Freeze adapted PRIEST causal online exchange',
          release_name='PRIEST causal online exchange source',
          release_body='Retained causal frame and bound author solver. No formal or physical execution.',
          formal_starts=0))
    save(ROOT/'ACTUAL_INPUT_RECOVERY.json', dict(proof, scope=priest_dynamic.SCOPE,
         source_sha256=file_sha(frozen)))
    return proof


def run():
    grant = read(ROOT/'AUTHORIZATION.json')
    path = ROOT/'PRIEST_SOURCE.json'
    frozen = read(path)
    recovery = read(ROOT/'ACTUAL_INPUT_RECOVERY.json')
    source_sha = file_sha(path)
    if (grant['priest_component_attempts'] != 1 or frozen['scope'] != priest_dynamic.SCOPE
            or recovery['source_sha256'] != source_sha or not recovery['release_id']
            or recovery['all_actual_Git_block_member_whole_index_SHA'] is not True
            or frozen['entry_body_sha256'] != sha256(priest_dynamic.entry_body()).hexdigest()):
        raise ValueError('PRIEST_CAUSAL_RECOVERY_OR_SCOPE')
    for name, expected in frozen['files'].items():
        if file_sha(REPO/name) != expected:
            raise ValueError('PRIEST_CAUSAL_SOURCE_CHANGED:'+name)
    owned = ROOT/'qualification/PRIEST'
    group = Group()
    boot = identity(os.getpid())['boot_id']
    child = None
    owner = None
    out = owned/'actual'
    try:
        def claim(deadlines):
            owned.mkdir(parents=True, exist_ok=False)
            (owned/'actual').mkdir()
            proof = {key:frozen[key] for key in ('input_sha256','request_sha256','kernel_source_sha256')}
            save(owned/'APPROVAL.json', dict(deadlines, **proof, scope=frozen['scope'], boot_id=boot,
                source_sha256=source_sha, models_authorized=False, maximum_author_calls=1,
                maximum_projection_calls=1, original_vehicle_steps_allowed=0))
            save(owned/'ONCE.json', dict(boot_id=boot, method='PRIEST', attempts=1,
                started_unix=time.time(), source_sha256=source_sha, original_vehicle_steps_allowed=0))

        deadline = claim_with_deadlines(frozen, grant, claim)['hard_stop_monotonic']
        endpoint = group.endpoint('PRIEST')
        command = ['taskset', '-c', '3', 'nice', '-n', '19',
                   *namespace(REPO, HERE/'priest_dynamic.py', out), str(ROOT)]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='', MUJOCO_GL='osmesa',
                   OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
                   NUMEXPR_NUM_THREADS='1', JAX_PLATFORM_NAME='cpu', JAX_ENABLE_X64='1')
        child = subprocess.Popen(command, cwd=REPO, env=env, stdin=endpoint,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        owner = identity(child.pid)
        save(owned/'OWNED_CHILD.json', owner)
        with selectors.DefaultSelector() as selector, (owned/'OWNER_CONSOLE.bin').open('xb') as log:
            attach_error = None
            try:
                group.attach('PRIEST', child)
            except (OSError, ValueError) as error:
                attach_error = error
                stop(child)
            selector.register(child.stdout, selectors.EVENT_READ)
            while selector.get_map():
                if time.monotonic() >= deadline or log.tell() > 1024**2 - 16384:
                    raise TimeoutError('PRIEST_CAUSAL_OWNER_TIME_OR_CONSOLE_LIMIT')
                for key, _ in selector.select(.25):
                    data = os.read(key.fd, 16384)
                    if data:
                        log.write(data)
                    else:
                        selector.unregister(key.fileobj)
            log.flush()
            os.fsync(log.fileno())
            if attach_error is not None:
                raise attach_error
        child.wait(timeout=5)
        path = out/'RESULT.json'
        result = read(path)
        completion = dict(closed=True, returned=child.returncode, identity=owner,
            result_sha256=file_sha(path), passed=child.returncode == 0 and result['passed'] is True,
            new_formal_starts=0, physical_native=0)
        save(owned/'COMPLETION.json', completion)
        return completion
    except BaseException as error:
        if child is not None:
            stop(child)
            path = out/'RESULT.json'
            save(owned/'COMPLETION.json', dict(closed=True, passed=False, identity=owner,
                 returned=child.returncode, host_error=repr(error),
                 result_sha256=file_sha(path) if path.is_file() else None,
                 new_formal_starts=0, physical_native=0))
        raise
    finally:
        if child is not None:
            stop(child)
        for parent, endpoint in group.pending.values():
            parent.close()
            endpoint.close()
        group.pending.clear()
        group.close()


if __name__ == '__main__':
    if os.sched_getaffinity(0) != {5}:
        raise ValueError('PRIEST_CAUSAL_HOST_CPU5_REQUIRED')
    operation = {'prepare': prepare, 'publish': publish_source, 'run': run}[sys.argv[1]]
    print(operation(), flush=True)
