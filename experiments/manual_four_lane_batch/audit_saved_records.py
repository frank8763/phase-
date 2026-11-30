"""Independent checks of preserved records from the censored formal run."""

from hashlib import sha256
import io
import json

from experiments.manual_four_lane_batch.check_saved_batch import CORPUS, load
from experiments.v2334_four_lane_io.console import reads


def audit_wires():
    groups, _ = load()
    journal = json.loads((CORPUS/'APPLIED_JOURNAL.json').read_bytes())
    applied = [row for row in journal if row['phase'] == 'FILTER_RECEDING_CURRENT']
    results = []
    for i, records in sorted(groups.items()):
        stem = f'FILTER_QUERY_{i:04d}_'
        wire = json.loads(records[stem+'WIRE.json'])
        value = json.loads(records[stem+'INPUT.json'])
        result = json.loads(records[stem+'RESULT.json'])
        proposal = json.loads(records[stem+'PROPOSAL.json'])
        raw = wire['text'].encode()
        ack = dict(sequence=i, bytes=len(raw), sha256=sha256(raw).hexdigest())
        assert all(wire[k] == v for k, v in ack.items())
        assert result['transport_ack'] == ack and json.loads(raw) == value
        assert result['answer']['proposal'] == proposal
        assert proposal['input_sha256'] == value['current']['input_sha256']
        assert proposal['origin_native'] == 5*i
        if 5*i < len(applied):
            rows = applied[5*i:5*(i+1)]
            assert len(rows) == 5 and all(row['applied'] and row['request'] == proposal['raw_request']
                                          for row in rows)
        results.append(result)
    assert len(applied) == 835 and len(applied) // 5 == len(results) - 1

    buffer = bytearray()
    end_error = None
    try:
        with (CORPUS/'FILTER_NATIVE_CONSOLE.phlog').open('rb') as stream:
            for channel, data in reads(stream):
                if channel == 0:
                    buffer.extend(data)
    except ValueError as error:
        if str(error) != 'CONSOLE_INCOMPLETE_READ':
            raise
        end_error = str(error)
    lines = buffer.split(b'\n')[:-1]
    prefix = b'FILTER_REPLY '
    replies = [json.loads(line[len(prefix):]) for line in lines if line.startswith(prefix)]
    assert 0 < len(replies) < len(results) and replies == results[:len(replies)]
    assert not any(line.startswith(b'FILTER_CLOSED ') for line in lines)
    return dict(saved_request_reply_pairs=len(results), applied_normal_native=len(applied),
                console_prefix_reply_matches=len(replies), console_complete=False,
                console_terminal_error=end_error)


def audit_depth():
    import numpy as np

    groups, _ = load()
    exact_deflate = 0
    for i, records in sorted(groups.items()):
        name = f'SCCR_DEPTH_{5*i:06d}'
        record = json.loads(records[name+'.json'])
        raw = records[name+'.npz']
        assert record['raw_frame_sha256'] == sha256(raw).hexdigest()
        with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
            assert archive.files == ['depth']
            depth = archive['depth'].copy()
        assert list(depth.shape) == record['shape'] == [64, 64]
        assert str(depth.dtype) == record['dtype'] and np.isfinite(depth).all()
        # Independent implementation of the 3x8 depth feature reduction.
        limited = np.clip(depth, 0., 5.)
        observed = np.asarray([float(limited[row-3:row+4, col:col+8].mean()) / 5.
                               for row in (19, 32, 44) for col in range(0, 64, 8)],
                              dtype=np.float32)
        assert observed.tobytes() == np.asarray(record['packet']['depth24'], dtype=np.float32).tobytes()
        encoded = io.BytesIO()
        np.savez_compressed(encoded, depth=depth)
        exact_deflate += encoded.getvalue() == raw
    return dict(independently_recomputed_depth24=len(groups), exact_original_npz_reserializations=exact_deflate)


if __name__ == '__main__':
    import sys

    checks = {'wire': audit_wires, 'depth': audit_depth}
    print(json.dumps(checks[sys.argv[1]](), sort_keys=True))
