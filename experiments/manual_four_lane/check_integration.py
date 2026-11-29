"""Finite OS/transport/source checks; ZERO algorithm/model/physics trials."""
import concurrent.futures
import hashlib
import io
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import time
from types import SimpleNamespace

R = Path(__file__).resolve().parents[2]


def check_channel():
    from experiments.manual_four_lane.channel import FrameChannel
    channel = FrameChannel(maximum_frames=11520)
    remote = channel.child.makefile('rb')

    def receive():
        size = 0
        digest = hashlib.sha256()
        for i in range(11520):
            raw = remote.readline()
            assert raw == json.dumps(dict(sequence=i), allow_nan=False).encode()+b'\n'
            size += len(raw)
            digest.update(raw)
        assert remote.readline() == b''
        return dict(frames=11520, bytes=size, sha256=digest.hexdigest())

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(receive)
        for i in range(11520):
            proof = channel.send(dict(sequence=i))
            assert proof['sequence'] == i
            if i == 6000:
                # This slot was unreachable through the old 6000-frame class.
                assert channel.frames == 6001
            try:
                channel.acknowledge(dict(proof, sha256='0'*64))
            except ValueError:
                pass
            else:
                raise AssertionError('WRONG_ACK_ACCEPTED')
            channel.acknowledge(proof)
        try:
            channel.send(dict(sequence=11520))
        except ValueError:
            pass
        else:
            raise AssertionError('FRAME_11521_ACCEPTED')
        channel.finish_input()
        report = future.result(timeout=10)
    remote.close()
    channel.close()
    return report


def check_console_EOF():
    from experiments.manual_four_lane.peer import drain
    from experiments.v2334_four_lane_io.console import Journal, reads
    # A real stdlib child emits bytes AFTER its close marker, including
    # undecodable UTF-8. This is a transport regression, not an algorithm.
    code = "import os;os.write(1,b'FILTER_CLOSED {}\\n'+b'X'*70001+b'\\xff');os.write(2,b'E'*19001+b'\\x00')"
    p = subprocess.Popen([sys.executable, '-B', '-c', code], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    selector = selectors.DefaultSelector()
    for stream in (p.stdout,p.stderr):
        selector.register(stream, selectors.EVENT_READ)
    stream = io.BytesIO()
    client = SimpleNamespace(p=p, sel=selector, console=Journal(stream, sync=lambda: None),
                             log_bytes=0, log_chunks=0, log_digest=hashlib.sha256())
    try:
        drain(client, time.monotonic()+10)
        assert p.wait(timeout=5) == 0 and not selector.get_map()
        report = client.console.close()
        decoded = list(reads(io.BytesIO(stream.getvalue())))
        stdout = b''.join(b for ch,b in decoded if ch==0)
        stderr = b''.join(b for ch,b in decoded if ch==1)
        assert stdout == b'FILTER_CLOSED {}\n'+b'X'*70001+b'\xff'
        assert stderr == b'E'*19001+b'\x00'
        assert report['data_bytes'] == len(stdout)+len(stderr) == client.log_bytes
        assert report['observed_bytes_sha256'] == client.log_digest.hexdigest()
        return dict(actual_child_exited=True, both_streams_actual_EOF=True,
                    stdout_bytes=len(stdout), stderr_bytes=len(stderr), journal=report)
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(timeout=5)
        selector.close()
        p.stdout.close()
        p.stderr.close()


def check_sources():
    from experiments.manual_four_lane.client_source import receipt as client
    from experiments.manual_four_lane.sccr_source import receipt as sccr
    result = dict(client=client(), sccr=sccr(), files={})
    for path in sorted(Path(__file__).absolute().parent.glob('*.py')):
        raw = path.read_bytes()
        compile(raw, str(path), 'exec', dont_inherit=True)
        result['files'][str(path.relative_to(R))] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    return result


def main():
    if os.sched_getaffinity(0) != {0}:
        raise ValueError('SOFTWARE_INTEGRATION_CHECK_CPU0')
    started = time.monotonic()
    result = dict(scope='NEW_MANUAL_LOOP_AND_TRANSPORT_SOFTWARE_INTEGRATION',
                  sources=check_sources(), channel=check_channel(), console_EOF=check_console_EOF(),
                  actual_CPU=sorted(os.sched_getaffinity(0)), algorithm_starts=0,
                  model_native_replay_scientific_audit=0, formal48=0,
                  limitation='No production context/source/physical/auditor admission by these software checks')
    result['wall_s'] = time.monotonic()-started
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
