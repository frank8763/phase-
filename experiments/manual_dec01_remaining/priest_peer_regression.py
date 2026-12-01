"""Exercise PRIEST's isolated request ingress with its retained real first frame."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from experiments.manual_dec01_remaining import afternoon_peer as peer
from experiments.manual_four_lane.launch_initializer_qualification import save, stop
from experiments.v2302_integrated_psf_capability.assembly import namespace
from experiments.v2334_four_lane_io.entry_support import Group


SOURCE = REPO/'runs/manual_dec01_priest_callback_production'
OUT = REPO/'runs/manual_dec01_priest_stream_repair'
WIRE = SOURCE/'online_qualification/PRIEST/actual/WIRE.json'
ENTRY = Path(__file__).resolve()


def worker(mode, expected):
    sys.path[:0] = [str(REPO/'experiments/manual_four_lane'),
                    str(REPO/'experiments/v2271_joined_initializer_recording_driver')]
    import context
    from experiments.manual_four_lane.native_affinity import install as seal
    from experiments.v2333_manual_four_cpu.resource_policy import install, report
    from experiments.v2334_four_lane_io.entry_support import receive

    install('PRIEST')
    seal()
    locks, identity = receive('PRIEST')
    try:
        assert len(locks) == 2 and identity['actual_cpu'] == [3]
        assert not os.get_blocking(0)
        if mode == 'child_error':
            raise RuntimeError('REGRESSION_CHILD_FAILED_BEFORE_REQUEST')

        stream = sys.stdin.buffer if mode == 'old' else peer.request_stream()
        print('READY', flush=True)
        if mode != 'production_receive':
            frame = stream.readline(1024**2+1)
            eof = stream.read(1) == b''
            print(json.dumps(dict(blocking=os.get_blocking(0), frame_bytes=len(frame),
                                  input_sha256=sha256(frame).hexdigest(), eof=eof)), flush=True)
            return

        from experiments.manual_dec01_remaining import priest_online
        from experiments.manual_dec01_remaining.priest_worker import serve

        _, files = peer.sources(SOURCE, 'PRIEST')
        changed = [name for name, digest in files.items() if peer.sha(REPO/name) != digest]
        assert changed == [str(Path(peer.__file__).relative_to(REPO))]
        files[changed[0]] = peer.sha(REPO/changed[0])
        first = json.loads(WIRE.read_bytes())['frame']['current']
        grant = dict(scope='PRIEST_TRANSPORT_REGRESSION_ZERO_OPTIMIZER',
                     run_id=first['run_id'], first_input_sha256=first['input_sha256'],
                     absolute_deadline_unix=time.time()+30, hard_stop_monotonic=time.monotonic()+30)

        class ReachedSolverBoundary(Exception):
            pass

        def check_request_without_solving(message, *, expected_sequence, source, port,
                                          budget, jax, **_):
            ack = priest_online.frame_ack(message)
            assert ack['sha256'] == expected
            assert message == priest_online.request(message['frame'], message['selected'], port,
                                                    source, sequence=expected_sequence)
            assert not any(budget.counts[key] for key in ('constructor_attempts', 'optimizer_call_attempts'))
            assert all(context.sha(REPO/name) == digest for name, digest in source.items())
            print(json.dumps(dict(ack=ack, backend=jax.devices()[0].platform,
                                  x64=jax.config.x64_enabled, source_entries=len(source),
                                  candidate_overrides=changed, resources=report(),
                                  optimizer_calls=0, vehicle_steps=0)), flush=True)
            raise ReachedSolverBoundary

        priest_online.solve = check_request_without_solving
        try:
            serve(context, files, grant)
        except ReachedSolverBoundary:
            return
        raise AssertionError('REGRESSION_DID_NOT_REACH_PRODUCTION_REQUEST_BOUNDARY')
    finally:
        for fd in locks:
            os.close(fd)


def probe(mode, raw):
    target = OUT/mode
    target.mkdir()
    group = Group()
    child = None
    try:
        endpoint = group.endpoint('PRIEST')
        with group.pending['PRIEST'][0].dup() as outgoing:
            ns = namespace(REPO, ENTRY, target)
            ns[max(i for i, arg in enumerate(ns) if arg == '--bind')] = '--ro-bind'
            env = dict(os.environ, PHASE_FILTER_METHOD='PRIEST',
                       PHASE_UNIFIED_PSF_ROOT='batch-remaining-priest-callback',
                       JAX_PLATFORMS='cpu', JAX_ENABLE_X64='1', JAX_ENABLE_COMPILATION_CACHE='false')
            child = subprocess.Popen(['taskset', '-c', '3', 'nice', '-n', '19', *ns,
                                      'worker', mode, sha256(raw).hexdigest()],
                                     stdin=endpoint, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     bufsize=0, env=env, start_new_session=True)
            attach = group.attach

            def exercise_gap(method, process):
                receipt = attach(method, process)
                if mode == 'child_error':
                    assert process.wait(timeout=5) != 0
                else:
                    import select
                    assert select.select([process.stdout], [], [], 5)[0]
                    assert process.stdout.readline() == b'READY\n'
                    if mode == 'old':
                        process.wait(timeout=5)
                return receipt

            group.attach = exercise_gap
            error = None
            try:
                peer.exchange(group, child, outgoing, raw, target)
            except OSError as failure:
                error = type(failure).__name__
            output = (target/'STDOUT.bin').read_bytes()
            stderr = (target/'STDERR.bin').read_bytes()
            if mode == 'child_error':
                assert error and b'REGRESSION_CHILD_FAILED_BEFORE_REQUEST' in stderr
                return dict(transport_error=error, child_stderr_saved=True, returncode=child.returncode)
            assert child.returncode == 0 and not stderr, stderr.decode(errors='replace')
            value = json.loads(output)
            if mode == 'old':
                assert error and value['frame_bytes'] == 0 and not value['blocking']
            elif mode == 'fixed':
                assert error is None and value == dict(blocking=True, eof=True, frame_bytes=len(raw),
                                                       input_sha256=sha256(raw).hexdigest())
            else:
                assert error is None and value['ack']['bytes'] == len(raw)
            return dict(value, transport_error=error)
    finally:
        if child is not None:
            stop(child)
        for parent, child_socket in group.pending.values():
            parent.close()
            child_socket.close()
        group.pending.clear()
        group.close()


def main():
    assert os.sched_getaffinity(0) == {5}
    completion = peer.read(SOURCE/'online_qualification/PRIEST/COMPLETION.json')
    assert completion['closed'] and not completion['passed']
    OUT.mkdir()
    raw = WIRE.read_bytes()
    results = {mode:probe(mode, raw) for mode in
               ('old', 'fixed', 'child_error', 'production_receive')}
    report = dict(scope='PRIEST_ISOLATED_TRANSPORT_REGRESSION', prior_failure=completion,
                  wire_bytes=len(raw), wire_sha256=sha256(raw).hexdigest(), results=results,
                  optimizer_calls=0, vehicle_steps=0, new_qualification_once=0, formal_starts=0)
    save(OUT/'RESULT.json', report)
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    if len(sys.argv) > 1:
        worker(*sys.argv[2:])
    else:
        main()
