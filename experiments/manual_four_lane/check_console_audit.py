"""Independent console auditor regression in an isolated RAM-only runs tree."""
import io
import json
import os
from pathlib import Path

from experiments.manual_four_lane.audit_console import audit
from experiments.v2334_four_lane_io.console import Journal

R=Path(__file__).resolve().parents[2]


def main():
    if os.sched_getaffinity(0)!={0}:
        raise ValueError('SOFTWARE_CHECK_CPU0')
    root=R/'runs/manual_console_audit_fixture'
    root.mkdir()
    # These are protocol fixtures, not fake algorithm/Source success records.
    reply={'software_fixture':1}
    closed={'software_fixture_close':1}
    wire=b'FILTER_REPLY '+json.dumps(reply).encode()+b'\nFILTER_CLOSED '+json.dumps(closed).encode()+b'\n'
    path=root/'FILTER_NATIVE_CONSOLE.phlog'
    with path.open('xb')as f:
        writer=Journal(f)
        writer.append(0,wire[:9]);writer.append(1,b'\xff\x00 warning\n');writer.append(0,wire[9:])
        report=writer.close()
    def put(n,v):(root/n).write_text(json.dumps(v))
    def read(p):return json.loads(Path(p).read_bytes())
    put('FILTER_QUERY_0000_RESULT.json',reply)
    put('FILTER_NATIVE_CLOSED.json',closed)
    put('FILTER_NATIVE_CONSOLE.json',dict(lossless_journal=report,original_reads=report['reads'],
        bytes=report['data_bytes'],sha256=report['observed_bytes_sha256'],queries=1,
        streams_reached_EOF=True,returncode=0))
    result=audit(root,read)
    assert result['clean_peer_closed']and result['actual_saved_reply_matches']==1
    original=path.read_bytes();damaged=bytearray(original);damaged[-2]^=1;path.write_bytes(damaged)
    try:audit(root,read)
    except (ValueError,AssertionError):corrupt=True
    else:raise AssertionError('CORRUPT_BYTE_NOT_REFUSED')
    path.write_bytes(original);put('FILTER_QUERY_0000_RESULT.json',{'software_fixture':2})
    try:audit(root,read)
    except ValueError:mismatch=True
    else:raise AssertionError('MISMATCHED_SAVED_REPLY_NOT_REFUSED')
    print(json.dumps(dict(scope='NEW_CONSOLE_AUDITOR_SOFTWARE_FIXTURE_ONLY',
        exact_transcript=result,corrupt_byte_refused=corrupt,saved_reply_mismatch_refused=mismatch,
        algorithm_starts=0,model_native_replay_scientific_audit=0,formal48=0,
        all_writes_isolated_RAM_runs=True,host_disk_transport_copies=0),sort_keys=True))


if __name__=='__main__':main()
