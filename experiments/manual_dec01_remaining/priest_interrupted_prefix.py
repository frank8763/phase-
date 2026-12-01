"""Read the durable common_06 prefix without supplying missing close records."""

from hashlib import sha256
import json
from math import hypot
import os
from pathlib import Path
import sys

from experiments.manual_four_lane_batch.batch_records import BlockLookup, MAGIC, Reader
from experiments.manual_four_lane_batch.compact_paths import CompactPaths
from experiments.manual_four_lane_batch.console_budget import reads
from experiments.v2334_four_lane_io.entry_support import Group


class UnsealedPrefix(Reader):
    """Check every complete block of this interrupted file using the original decoder."""

    def __init__(self, stream, byte_count):
        BlockLookup.__init__(self, stream)
        self.blocks = 0
        self.chain = bytes(32)
        if stream.read(len(MAGIC)) != MAGIC:
            raise ValueError('WRONG_PREFIX_MAGIC')
        while stream.tell() < byte_count:
            if not self._next(byte_count, 196608):
                raise ValueError('UNEXPECTED_SEAL_IN_INTERRUPTED_PREFIX')
        if stream.tell() != byte_count or stream.read(1):
            raise ValueError('PREFIX_END_CHANGED')

    def evidence(self, path):
        return dict(bytes=path.stat().st_size, sha256=sha256(path.read_bytes()).hexdigest(),
                    blocks=self.blocks, members=len(self.index),
                    prefix_chain_sha256=self.chain.hex(), terminal_seal=False)


def run(root):
    if os.sched_getaffinity(0) != {5}:
        raise ValueError('CPU5_PREFIX_READBACK_ONLY')
    owner = root/'assignments/PRIEST/common_06'
    out = owner/'actual'
    completion_raw = (owner/'COMPLETION.json').read_bytes()
    completion = json.loads(completion_raw)
    if ((out/'RESULT.json').exists() or (out/'FILTER_NATIVE_CLOSED.json').exists()
            or completion['closed'] is not True or completion['result_sha256'] is not None
            or completion['host_error'] != "KeyboardInterrupt('GROUP_OWNER_SIGNAL:15')"):
        raise ValueError('EXPECTED_INTERRUPTED_COMMON06')
    group = Group()
    try:
        progress_path = out/'PROGRESS_RECORDS.bin'
        with progress_path.open('rb') as stream:
            progress = UnsealedPrefix(stream, progress_path.stat().st_size)
            navigation = progress.names('N*')
            steps = [json.loads(progress.read(name)) for name in navigation]
            for i, step in enumerate(steps, 1):
                if (step['queries'], step['normal_native'], step['actual_native']) != (i, 5*i, 5*i):
                    raise ValueError('INTERRUPTED_PROGRESS_SEQUENCE')
            progress_report = progress.evidence(progress_path)

        batch_path = out/'BATCH_RECORDS.bin'
        with batch_path.open('rb') as stream:
            batch = UnsealedPrefix(stream, batch_path.stat().st_size)
            records = CompactPaths(out, batch, numpy=None, fallback_npz=None,
                                   fallback_json=None, fallback_sha=None)

            def record(name):
                return records.read_json(out/name)

            commands = []
            replies = []
            projection_returns = 0
            bodies = []
            for q in range(len(steps) + 1):
                origin = record(f'cycle_{5*q:06d}_origin.json')
                if origin['origin_native'] != 5*q:
                    raise ValueError('INTERRUPTED_ORIGIN_SEQUENCE')
                bodies.append(origin['receipt']['packet']['body'])
                stem = f'FILTER_QUERY_{q:04d}'
                if stem+'_RESULT.json' not in batch.index:
                    if q != len(steps) or stem+'_WIRE.json' not in batch.index:
                        raise ValueError('INTERRUPTED_QUERY_FRONTIER')
                    break
                proposal = record(stem+'_PROPOSAL.json')
                reply = record(stem+'_RESULT.json')
                if proposal['origin_native'] != 5*q or reply['passed'] is not True:
                    raise ValueError('INTERRUPTED_PROPOSAL_REPLY_SEQUENCE')
                commands.append(proposal['raw_request'][0])
                replies.append(reply)
                projection_returns += reply['answer']['evidence']['PROJECTION_RAW_RETURN.json']['calls']
            if len(commands) != len(steps) or len(bodies) != len(steps) + 1:
                raise ValueError('PROGRESS_REPLY_COUNTS_DIFFER')
            batch_report = batch.evidence(batch_path)

        console_path = out/'FILTER_NATIVE_CONSOLE.phlog'
        complete_reads = 0
        console_streams = [bytearray(), bytearray()]
        with console_path.open('rb') as stream:
            for channel, data in reads(stream):
                console_streams[channel].extend(data)
                complete_reads += 1
        lines = console_streams[0].splitlines()
        wire_replies = [json.loads(line.removeprefix(b'FILTER_REPLY ')) for line in lines
                        if line.startswith(b'FILTER_REPLY ')]
        if wire_replies != replies or any(line.startswith(b'FILTER_CLOSED ') for line in lines):
            raise ValueError('INTERRUPTED_CONSOLE_REPLY_OR_PROTOCOL_CLOSE')
        frontier = json.loads(lines[-1].removeprefix(b'FILTER_PRIEST_WORK '))
        if (frontier['sequence'], frontier['phase'], frontier['pending_stage']) != (
                len(commands), 'DISPATCH_STARTED', 'CEM'):
            raise ValueError('UNEXPECTED_PEER_WORK_FRONTIER')

        drive_threshold = 0.005
        return dict(
            classification='TECHNICAL_CENSOR', verified_saved_prefix_only=True,
            completion_sha256=sha256(completion_raw).hexdigest(),
            progress=steps[-1], progress_records=progress_report, batch_records=batch_report,
            complete_proposals_and_replies=len(commands), next_query_recorded_without_reply=len(commands),
            saved_projection_returns_recounted=projection_returns, authoritative_NLP_returns=None,
            maximum_abs_proposed_speed_m_s=max(map(abs, commands)),
            original_actuator_drive_threshold_m_s=drive_threshold,
            proposals_crossing_drive_threshold=sum(abs(speed) >= drive_threshold for speed in commands),
            maximum_saved_origin_excursion_m=max(hypot(x-bodies[0][0], y-bodies[0][1]) for x, y, *_ in bodies),
            console=dict(bytes=console_path.stat().st_size, sha256=sha256(console_path.read_bytes()).hexdigest(),
                         complete_reads=complete_reads, journal_seal=True, peer_closed_message=False,
                         matching_saved_replies=len(wire_replies), last_logged_work=frontier),
            complete_record_replay_and_independent_audit_available=False,
            exact_actual_native_total=None, signal_sender=None,
        )
    finally:
        group.close()


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1]).absolute()), sort_keys=True))
