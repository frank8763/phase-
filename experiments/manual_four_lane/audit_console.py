"""Independent complete journal/stream/reply audit; no solver or model calls."""
import hashlib
import json
import os
from pathlib import Path

from experiments.v2334_four_lane_io.console import MAX_FILE_BYTES, reads


def identity(path):
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        raise ValueError('CONSOLE_REGULAR_FILE_REQUIRED')
    s = p.stat()
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns


def audit(out, read):
    out = Path(out)
    meta = read(out/'FILTER_NATIVE_CONSOLE.json')
    report = meta['lossless_journal']
    path = out/'FILTER_NATIVE_CONSOLE.phlog'
    before = identity(path)
    if before[2] > MAX_FILE_BYTES or before[2] != report['file_bytes']:
        raise ValueError('CONSOLE_FILE_SIZE')
    raw_hash, observed_hash = hashlib.sha256(),hashlib.sha256()
    streams = [hashlib.sha256(),hashlib.sha256()]
    counts, buffers = [0,0], [bytearray(),bytearray()]
    replies, closed, errors = [], [], []
    count = total = 0
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):
            raw_hash.update(block)
        f.seek(0)
        for channel, data in reads(f):
            observed_hash.update(data)
            streams[channel].update(data)
            counts[channel] += len(data)
            count += 1
            total += len(data)
            buf = buffers[channel]
            buf.extend(data)
            # The actual client also bounds each peer line by the aggregate
            # stream cap. Preserve non-protocol bytes without decoding them.
            while b'\n' in buf:
                line,_,rest = buf.partition(b'\n')
                buf[:] = rest
                for prefix, target in ((b'FILTER_REPLY ',replies),
                                       (b'FILTER_CLOSED ',closed),(b'FILTER_ERROR ',errors)):
                    if line.startswith(prefix):
                        if channel != 0:
                            raise ValueError('FILTER_PROTOCOL_ON_STDERR')
                        target.append(json.loads(line[len(prefix):]))
    if identity(path) != before:
        raise ValueError('CONSOLE_CHANGED_DURING_INDEPENDENT_AUDIT')
    expected = dict(file_sha256=raw_hash.hexdigest(), observed_bytes_sha256=observed_hash.hexdigest(),
                    data_bytes=total, reads=count, stream_bytes=counts,
                    stream_sha256=[h.hexdigest() for h in streams])
    if any(report[k] != value for k,value in expected.items()):
        raise ValueError('CONSOLE_JOURNAL_DIGEST_OR_READ_ACCOUNTING')
    if (meta['original_reads'] != count or meta['bytes'] != total
            or meta['sha256'] != observed_hash.hexdigest()):
        raise ValueError('CONSOLE_CLIENT_VS_INDEPENDENT_ACCOUNTING')
    # Query files include successful wire replies, including a clean rejected
    # proposal. Failed pending requests can leave an uncommitted reply; retain
    # that distinction instead of silently attributing it as a completed call.
    saved = sorted(out.glob('FILTER_QUERY_*_RESULT.json'))
    if len(saved) != meta['queries'] or len(replies) < len(saved):
        raise ValueError('CONSOLE_SAVED_QUERY_COUNT')
    for i,p in enumerate(saved):
        if p.name != f'FILTER_QUERY_{i:04d}_RESULT.json' or read(p) != replies[i]:
            raise ValueError('CONSOLE_ACTUAL_REPLY_VS_SAVED_RESULT')
    clean = bool(meta['streams_reached_EOF'] and meta['returncode'] == 0)
    if clean:
        if errors or len(closed) != 1 or len(replies) != len(saved):
            raise ValueError('CONSOLE_CLEAN_PEER_TERMINAL_PROTOCOL')
        if any(buffers) or read(out/'FILTER_NATIVE_CLOSED.json') != closed[0]:
            raise ValueError('CONSOLE_CLEAN_PEER_CLOSE_BYTES')
    return dict(scope='INDEPENDENT_EXACT_CONSOLE_AND_ACTUAL_WIRE_REPLIES',
                exact_observed_bytes=True, exact_streams_and_read_boundaries=True,
                actual_saved_reply_matches=len(saved), uncommitted_reply_count=len(replies)-len(saved),
                peer_EOF_reported=meta['streams_reached_EOF'], clean_peer_closed=clean,
                input_sha256=raw_hash.hexdigest(), new_solver_model_native_calls=0)
