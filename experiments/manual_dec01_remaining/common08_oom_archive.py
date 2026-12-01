"""Verify and archive the existing common_08 prefix after the Phase OOM."""

from hashlib import sha256
from io import BytesIO
import json
from math import dist
import os
from pathlib import Path
import subprocess

from experiments.manual_dec01_remaining import afternoon_formal
from experiments.manual_dec01_remaining.afternoon_peer import read, sha
from experiments.manual_dec01_remaining.priest_interrupted_prefix import UnsealedPrefix
from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.manual_four_lane_batch.compact_paths import CompactPaths
from experiments.manual_four_lane_batch.console_budget import reads
from experiments.v2334_four_lane_io.entry_support import Group


REPO = afternoon_formal.R
ROOT = REPO/'runs/manual_dec01_priest_steering_transition_production'
ASSIGNMENT = ROOT/'assignments/PRIEST/common_08'
UNIT = 'phase-priest-steering-transition-20261201.service'


def journal(*args):
    return subprocess.check_output(
        ['journalctl', *args, '--since', '2026-12-01 21:36:15',
         '--until', '2026-12-01 21:36:32', '--no-pager', '--output', 'short-iso'],
        text=True, timeout=10)


def prefix_report():
    actual = ASSIGNMENT/'actual'
    completion = read(ASSIGNMENT/'COMPLETION.json')
    term = read(ROOT/'CONTINUATION_TERMINATION_SIGNAL.json')
    continuation = read(ROOT/'DEPARTURE_CONTINUATION_COMPLETION.json')
    once = read(ASSIGNMENT/'PILOT_ONCE_CLAIM.json')
    assert once['formal_assignment'] and once['attempts']==1 and once['task_id']=='common_08'
    assert completion['closed'] and completion['source_unchanged'] and completion['result_sha256'] is None
    assert completion['host_error']=="KeyboardInterrupt('GROUP_OWNER_SIGNAL:15')"
    assert continuation['formal_once'] and continuation['stage']=='FORMAL' and not continuation['passed']
    assert term['signo']==15 and term['stage']=='FORMAL' and not (actual/'RESULT.json').exists()

    kernel = journal('-k', '--grep', f'{UNIT}|Killed process 706162')
    service = journal('--user', '-u', UNIT)
    assert 'global_oom' in kernel and 'pid=706162' in kernel
    assert 'Killed process 706162' in kernel and 'anon-rss:26094260kB' in kernel
    assert "Failed with result 'oom-kill'" in service and f"systemd[{term['sender_pid']}]" in service

    progress_path = actual/'PROGRESS_RECORDS.bin'
    batch_path = actual/'BATCH_RECORDS.bin'
    p = UnsealedPrefix(BytesIO(progress_path.read_bytes()), progress_path.stat().st_size)
    batch = UnsealedPrefix(BytesIO(batch_path.read_bytes()), batch_path.stat().st_size)
    records = CompactPaths(actual, batch, numpy=None, fallback_npz=None, fallback_json=None,
                           fallback_sha=None)
    progress = [json.loads(p.read(name)) for name in p.names('N*')]
    assert len(progress)==234
    replies = []
    bodies = []
    for sequence, step in enumerate(progress):
        native = 5*sequence
        stem = f'FILTER_QUERY_{sequence:04d}'
        origin = records.read_json(actual/f'cycle_{native:06d}_origin.json')
        applied = records.read_json(actual/f'cycle_{native:06d}_executed.json')
        proposal = records.read_json(actual/(stem+'_PROPOSAL.json'))
        reply = records.read_json(actual/(stem+'_RESULT.json'))
        assert origin['origin_native']==applied['origin_native']==proposal['origin_native']==native
        assert applied['executed_native']==5 and applied['query']==sequence
        assert step['queries']==sequence+1 and step['actual_native']==step['normal_native']==native+5
        assert reply['passed'] and reply['transport_ack']['sequence']==sequence
        replies.append(reply)
        bodies.append(origin['receipt']['packet']['body'])
    frontier = 5*len(progress)
    origin = records.read_json(actual/f'cycle_{frontier:06d}_origin.json')
    assert origin['origin_native']==frontier
    assert 'FILTER_QUERY_0234_WIRE.json' in batch.index and 'FILTER_QUERY_0234_RESULT.json' not in batch.index

    console_path = actual/'FILTER_NATIVE_CONSOLE.phlog'
    streams = [bytearray(), bytearray()]
    console_error = None
    with console_path.open('rb') as stream:
        try:
            for channel, payload in reads(stream):
                streams[channel].extend(payload)
        except ValueError as error:
            console_error = str(error)
    lines = streams[0].split(b'\n')[:-1]
    console_replies = [json.loads(line.removeprefix(b'FILTER_REPLY ')) for line in lines
                       if line.startswith(b'FILTER_REPLY ')]
    assert console_error=='CONSOLE_STORED_TRUNCATED' and len(console_replies)==232
    assert console_replies==replies[:len(console_replies)]

    body = origin['receipt']['packet']['body']
    return dict(task='common_08', method='PRIEST', classification='TECHNICAL_CENSOR',
                kernel_journal=kernel.splitlines(), phase_service_journal=service.splitlines(),
                kernel_global_oom=True, victim_host_pid=706162, victim_anon_rss_kib=26094260,
                termination_signal=term, completion_sha256=sha(ASSIGNMENT/'COMPLETION.json'),
                progress_records=p.evidence(progress_path), batch_records=batch.evidence(batch_path),
                last_verified_progress=progress[-1], saved_queries=len(replies),
                next_wire_without_saved_reply=len(replies), complete_console_replies=len(console_replies),
                console_terminal_seal=False, console_parse_error=console_error,
                console_sha256=sha(console_path), final_saved_origin=body,
                displacement_from_initial_m=dist(bodies[0][:2],body[:2]),
                goal_distance_m=dist(body[:2],read(ASSIGNMENT/'PILOT_TASK.json')['goal_xy']),
                formal_actual_native_total=None, formal_NLP_returns=None,
                whole_arrival_verified=False, full_state_record=False, numerical_replay=False,
                independent_audit=False)


def close():
    if os.sched_getaffinity(0)!={5} or ROOT.with_name(ROOT.name+'_formal_sync').exists():
        raise ValueError('COMMON08_UNUSED_PHASE_ARCHIVE_SCOPE_REQUIRED')
    Group().close()
    report = ROOT/'COMMON08_OOM_PREFIX.json'
    save(report,enc(prefix_report()))
    original_publish = afternoon_formal.publish_fresh
    extra = [str(path.relative_to(REPO)) for path in (
        Path(__file__),report,ROOT/'CONTINUATION_TERMINATION_SIGNAL.json',
        ROOT/'DEPARTURE_CONTINUATION_COMPLETION.json',ROOT/'CONTINUATION_CONSOLE.bin')]

    def publish(**options):
        options['code'] = sorted(set(options['code']+extra[:2]))
        options['members'] = sorted(set(options['members']+extra))
        options['summary']['verified_oom_prefix_sha256'] = sha(report)
        return original_publish(**options)

    afternoon_formal.publish_fresh = publish
    try:
        return afternoon_formal.close(ROOT,'PRIEST')
    finally:
        afternoon_formal.publish_fresh = original_publish


if __name__=='__main__':
    print(json.dumps(close(),sort_keys=True))
