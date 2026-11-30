"""Two CPU lanes exercise the new real client reader on saved reply bytes."""

from hashlib import sha256
import io
import json
import math
import os
import random
import selectors
import struct
import subprocess
import sys
import types
import zlib

from experiments.manual_four_lane import peer
from experiments.manual_four_lane_batch import console_source
from experiments.manual_four_lane_batch.check_saved_batch import CORPUS
from experiments.manual_four_lane_batch.check_wire_capacity import retained_pc_console
from experiments.manual_four_lane_batch.console_budget import Journal, reads
from experiments.v2334_four_lane_io.console import MAX_DATA, MAX_FILE_BYTES, reads as old_reads


def reply_line(method):
    if method == 'PCBF':
        return retained_pc_console()[0]
    prefix = bytearray()
    with (CORPUS/'FILTER_NATIVE_CONSOLE.phlog').open('rb') as stream:
        for channel, data in old_reads(stream):
            if channel == 0:
                prefix.extend(data)
                line, sep, _ = prefix.partition(b'\n')
                if sep and line.startswith(b'FILTER_REPLY '):
                    return bytes(line+sep)
    raise ValueError('SAVED_PSF_REPLY_MISSING')


def count_boundary(digest, channel, raw):
    digest.update(struct.pack('<BI',channel,len(raw)))
    digest.update(raw)


def client_class():
    # This fixture supplies only imports to load the exact derived class.
    # No owner initialization, peer launch or model authorization is executed.
    root = console_source.ROOT.parent.parent
    fake = types.SimpleNamespace(R=root, C=root, O=root, read=None, load=None,
                                 remaining=lambda _: 1700)
    sys.modules['context'] = fake
    try:
        scope = {}
        exec(compile(console_source.client_body(), '<new-console-client-fixture>', 'exec'), scope)
    finally:
        del sys.modules['context']
    return scope['Client']


def run(method):
    assert method in {'PSF','PCBF'}
    assert os.sched_getaffinity(0) == ({0} if method == 'PSF' else {1})
    body = reply_line(method)
    expected_reply = json.loads(body[13:])
    queries = math.ceil((51*1024**2)/len(body))
    assert queries <= 11520
    closing = b'FILTER_CLOSED {"closed":true}\n'
    footnote = b'diagnostic stderr\n'
    driver = (
        'import sys\n'
        'line=bytes.fromhex(sys.argv[1])\n'
        'for _ in range(int(sys.argv[2])): sys.stdout.buffer.write(line)\n'
        'sys.stdout.buffer.write(bytes.fromhex(sys.argv[3]));sys.stdout.buffer.flush()\n'
        'sys.stderr.buffer.write(bytes.fromhex(sys.argv[4]));sys.stderr.buffer.flush()\n'
    )
    cls = client_class()
    client = cls.__new__(cls)
    boundaries = sha256()
    class Tap(Journal):
        def append(self, channel, raw):
            count_boundary(boundaries,channel,raw)
            super().append(channel,raw)
    with io.BytesIO() as stream:
        client.console = Tap(stream, sync=lambda:None)
        client.messages, client.buffers = [], {}
        client.log_bytes = client.log_chunks = 0
        client.log_digest = sha256()
        client.w = None
        with subprocess.Popen([sys.executable,'-c',driver,body.hex(),str(queries),closing.hex(),footnote.hex()],
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE) as process:
            client.p = process
            with selectors.DefaultSelector() as client.sel:
                for handle in (process.stdout,process.stderr):
                    client.sel.register(handle,selectors.EVENT_READ)
                    client.buffers[handle.fileno()] = bytearray()
                try:
                    for _ in range(queries):
                        assert client.wait('FILTER_REPLY ', 20) == expected_reply
                    assert client.wait('FILTER_CLOSED ', 20) == {'closed':True}
                    import time
                    peer.drain(client,time.monotonic()+10)
                    assert process.wait(timeout=3)==0 and not client.sel.get_map()
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=3)
        receipt = client.console.close()
        total = queries*len(body)+len(closing)+len(footnote)
        assert receipt['data_bytes'] == client.log_bytes == total > MAX_DATA
        assert receipt['reads'] == client.log_chunks
        assert receipt['observed_bytes_sha256'] == client.log_digest.hexdigest()
        assert receipt['file_bytes'] <= MAX_FILE_BYTES
        assert receipt['file_sha256'] == sha256(stream.getbuffer()).hexdigest()
        original = sha256()
        check = sha256()
        count = 0
        stream.seek(0)
        for ch, raw in reads(stream):
            count_boundary(check,ch,raw)
            original.update(raw)
            count += 1
        assert check.digest() == boundaries.digest() and count == receipt['reads']
        assert original.hexdigest() == receipt['observed_bytes_sha256']
        damaged = stream.getvalue()
        for data in (damaged[:-1], damaged + b'x',
                     damaged[:40]+bytes([damaged[40]^1])+damaged[41:]):
            try:
                drain_decoder(data)
            except (ValueError,zlib.error):
                continue
            raise AssertionError('CONSOLE_DECODER_ACCEPTED_DAMAGED_CAPTURE')
    raw_cap_test = raw_capacity()
    fingerprints = {fn.__name__:sha256(fn()).hexdigest() for fn in
                    (console_source.client_body,console_source.factory_body,console_source.audit_body)}
    return dict(method=method, repeated_saved_replies=queries, recorded_logical_bytes=total,
                original_read_boundary_sha256=boundaries.hexdigest(), receipt=receipt,
                source_body_sha256=fingerprints, original_read_cap_crossed=True,
                independent_roundtrip=True, all_os_reads_match=True,
                corrupt_truncated_and_trailing_rejected=True, raw_capacity_guard=raw_cap_test,
                production_qualified=False, solver_calls=0, actual_native=0, replay_native=0)


def drain_decoder(data):
    for _ in reads(io.BytesIO(data)):
        pass


def raw_capacity():
    cap = 120_000
    rng = random.Random(42)
    with io.BytesIO() as stream:
        journal = Journal(stream,sync=lambda:None, stored_cap=cap)
        while journal.next_read_limit:
            journal.append(0,rng.randbytes(journal.next_read_limit))
        receipt = journal.close()
        stream.seek(0)
        decoded = sum(len(raw) for _,raw in reads(stream, stored_cap=cap))
        assert 0<decoded==receipt['data_bytes'] and receipt['file_bytes']<=cap
        return dict(stored_cap=cap,stored_bytes=receipt['file_bytes'],decoded_bytes=decoded,
                    refused_before_next_os_read=True)


if __name__ == '__main__':
    print(json.dumps(run(sys.argv[1]),sort_keys=True))
