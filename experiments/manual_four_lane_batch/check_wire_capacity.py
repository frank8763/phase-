"""Test exact wire references and the encoded console budget from real replies."""

from collections import defaultdict
from hashlib import sha256
import io
import json
from pathlib import Path

from experiments.manual_four_lane_batch.batch_records import Reader, Writer
from experiments.manual_four_lane_batch.check_saved_batch import CAP, CORPUS, load
from experiments.manual_four_lane_batch.wire_records import audit, capture, decode, encode, input_name
from experiments.v1436_pathlib_control_rename.bounded_io import OutputBoundary
from experiments.v2334_four_lane_io.console import MAX_DATA, reads


ROOT = Path(__file__).resolve().parents[2]


def storage(groups, use_references):
    all_records = {name: raw for group in groups.values() for name, raw in group.items()}
    with io.BytesIO() as stream:
        writer = Writer(stream, byte_cap=CAP, reserve_final_batch=True)
        for _, group in sorted(groups.items()):
            for name, raw in sorted(group.items()):
                encoded = encode(name, raw, all_records.__getitem__) if use_references else raw
                writer.append(name, encoded)
            writer.flush()
        receipt = writer.close()
        stream.seek(0)
        reader = Reader(stream, byte_cap=CAP)
        assert set(reader.names()) == set(all_records)
        for _, group in sorted(groups.items()):
            for name, raw in group.items():
                recovered = decode(name, reader.read(name), reader.read)
                assert recovered == raw
        return receipt


def retained_pc_console():
    case = ROOT/'runs/manual_online_peer_source/qualification/PCBF/actual'
    saved = json.loads((case/'RESULT.json').read_bytes())
    with (case/'PEER_CONSOLE.phlog').open('rb') as stream:
        data = list(reads(stream))
    stdout = b''.join(raw for ch, raw in data if ch == 0)
    stderr = b''.join(raw for ch, raw in data if ch == 1)
    assert sha256((stdout+stderr) if not stderr else b''.join(raw for _,raw in data)).hexdigest() == saved['console']['observed_bytes_sha256']
    lines = stdout.splitlines(keepends=True)
    exact, = [line for line in lines if line.startswith(b'FILTER_REPLY ')
              and json.loads(line[13:]) == saved['reply']]
    closed, = [line for line in lines if line.startswith(b'FILTER_CLOSED ')]
    residual = len(stdout) + len(stderr) - len(exact) - len(closed)
    return exact, dict(original_stdout_bytes=len(stdout), original_stderr_bytes=len(stderr),
                       original_read_count=len(data), original_protocol_reply_bytes=len(exact),
                       original_protocol_close_bytes=len(closed), outside_control_protocol_bytes=residual)


def console_bounds(groups):
    """Lower bound the unchanged successful reply shape using invariants."""
    pc_line, pc_stream = retained_pc_console()
    pc = json.loads(pc_line[13:])
    ps = [json.loads(group[f'FILTER_QUERY_{i:04d}_RESULT.json'])
          for i, group in sorted(groups.items())]
    labels = ps[0]['answer']['numerical']['constraint_labels']
    assert all(r['answer']['numerical']['constraint_labels'] == labels for r in ps)
    assert pc['answer']['numerical']['constraint_labels'] == labels
    # All labels in the static map are still present when causal constraints
    # are appended. Compact separators and an integer zero give short lower
    # bounds even for a serializer that emits more whitespace or float digits.
    shapes = defaultdict(dict)
    for name, reply in [('PSF', ps[0]), ('PCBF', pc)]:
        numeric = reply['answer']['numerical']
        assert len(numeric['commands']) == 8 and len(numeric['states']) == 9
        assert all(len(row) == 3 and row[2] is False for row in numeric['commands'])
        assert all(len(row) == 3 for row in numeric['states'])
        n = len(labels)
        returns = reply['answer']['returns']
        assert len(returns) == (2 if name == 'PCBF' else 1)
        assert [len(row['x']) for row in returns] == ([16+n,16] if name == 'PCBF' else [16])
        skeleton = dict(answer=dict(
            numerical=dict(constraint_labels=labels, slacks=[0]*n,
                           commands=[[0,0,False]]*8, states=[[0,0,0]]*9),
            returns=[dict(x=[0]*len(row['x'])) for row in returns],
            proposal=dict(input_sha256='0'*64)),
            transport_ack=dict(sha256='0'*64))
        minimum = len(b'FILTER_REPLY \n')+len(json.dumps(skeleton, separators=(',', ':')).encode())
        shapes[name] = dict(static_labels=n, minimum_success_reply_bytes=minimum,
                            max_success_replies_in_existing_console=MAX_DATA//minimum,
                            minimum_console_bytes_for_11520=minimum*11520,
                            exceeds_console_cap=minimum*11520>MAX_DATA)
    return dict(cap_bytes=MAX_DATA, methods=shapes,
                actual_retained_pcbf_reply_bytes=len(pc_line),
                actual_retained_pcbf_console_breakdown=pc_stream,
                actual_retained_psf_result_count=len(ps))


def check_bad_ack(groups):
    first = groups[0]
    name = 'FILTER_QUERY_0000_WIRE.json'
    value = first[name]
    source = first[input_name(0)]
    short = encode(name, value, lambda _:source)
    assert decode(name, short, lambda _:source) == value
    for damaged, changed in ((short[:-1], source),
                             (short[:-1]+bytes([short[-1]^1]), source),
                             (short, b'{}')):
        try:
            decode(name, damaged, lambda _:changed)
        except ValueError:
            continue
        raise AssertionError('WIRE_REFERENCE_ACCEPTED_WRONG_INPUT_OR_SHA')


def check_capture(output, groups):
    output = Path(output).absolute()
    root = ROOT/'runs/manual_four_lane_wire_capacity'
    if output != root or not root.is_dir() or root.resolve() != root:
        raise ValueError('WIRE_CHECK_OUTPUT_SCOPE')
    charged = []
    archive = output/'BATCH_RECORDS.bin'

    def charge(path, size):
        assert path == archive and sum(charged) + size <= 8*1024**2
        charged.append(size)

    options = dict(byte_cap=8*1024**2,
                   fallback_json=lambda p:json.loads(p.read_bytes()),
                   fallback_npz=None,
                   fallback_sha=lambda p:sha256(p.read_bytes()).hexdigest())
    inputs = {}
    with OutputBoundary(output, charge):
        with capture(output, **options) as records:
            for i in (0, 83, 167):
                names = input_name(i), f'FILTER_QUERY_{i:04d}_WIRE.json'
                for name in names:
                    raw = groups[i][name]
                    records.write_json(output/name, json.loads(raw))
                    assert records.sha(output/name) == sha256(raw).hexdigest()
                    inputs[name] = raw
                assert names[0] in records.writer.lookup.index
            receipt = records.writer.close()
    assert charged[0] == 8192 and sum(charged) == archive.stat().st_size+8192
    with audit(output, **options) as records:
        assert records.verify_all(output)['records'] == 6
        for name, raw in inputs.items():
            assert not (output/name).exists()
            assert records.sha(output/name) == sha256(raw).hexdigest()
    return dict(receipt, original_open_and_emitted_bytes_charged=sum(charged),
                file_sha256=sha256(archive.read_bytes()).hexdigest(), physical_file_count=1)


def run(output=None):
    groups, missing = load()
    assert sha256((CORPUS/'RESULT.json').read_bytes()).hexdigest() == (
        json.loads((CORPUS.parent/'COMPLETION.json').read_bytes())['result_sha256'])
    without = storage(groups, False)
    with_refs = storage(groups, True)
    check_bad_ack(groups)
    names = [name for group in groups.values() for name in group if name.endswith('_WIRE.json')]
    live = None if output is None else check_capture(output, groups)
    return dict(scope='PHASE_WIRE_REFERENCE_CAPACITY_ON_SEALED_ACTUAL_RECORDS',
                baseline=without, with_references=with_refs, exact_wire_records=len(names),
                encoded_bytes_saved=without['bytes']-with_refs['bytes'],
                corrupted_ack_or_input_rejected=True, prior_uncommitted_members=missing,
                console=console_bounds(groups), intercepted_candidate_disk_run=live,
                actual_native=0, full_replay_or_audit=0,
                new_formal_starts=0, complete_production_capacity_qualified=False)


def run_depth(disk_output=None):
    """Use the real typed producer and a fresh independent sealed reader."""
    import struct
    import zipfile
    import numpy as np
    from experiments.manual_four_lane_batch.record_access import LiveWriter
    from experiments.manual_four_lane_batch.depth_capacity import (
        FRAME_MAGIC, FRAME_HEADER, MAX_NPZ, encode_frame, decode_frame, frame_array,
        recorded_frame_bound,
    )
    from experiments.manual_four_lane_batch.wire_records import (
        DepthWireRecords, depth_capture, depth_audit,
    )

    groups, missing = load()
    expected = {n:b for rs in groups.values() for n,b in rs.items()}
    output = ROOT/'runs/manual_depth_logical_memory_only'
    assert not output.exists()
    options = dict(numpy=np, fallback_npz=np.load,
                   fallback_json=lambda p:json.loads(p.read_bytes()),
                   fallback_sha=lambda p:sha256(p.read_bytes()).hexdigest())

    class View:
        def __init__(self, buffer):
            self.buffer, self.cursor = buffer, 0
        def seek(self, offset):
            self.cursor = offset
        def read(self, count):
            with self.buffer.getbuffer() as memory:
                raw = bytes(memory[self.cursor:self.cursor+count])
            self.cursor += len(raw)
            return raw

    with io.BytesIO() as stream:
        writer = LiveWriter(stream, View(stream), byte_cap=CAP,
                            sync=lambda:None)
        access = DepthWireRecords(output, None, writer=writer, **options)
        for _, records in sorted(groups.items()):
            for name, raw in sorted(records.items()):
                if name.endswith('.json'):
                    access.write_json(output/name, json.loads(raw))
                else:
                    with np.load(io.BytesIO(raw), allow_pickle=False) as array:
                        access.write_depth(output/name, {'depth':array['depth']}, np)
            writer.flush()
            assert not writer.pending
            for name, raw in records.items():
                assert access.sha(output/name) == sha256(raw).hexdigest()
            assert len(access.depth_cache) <= 32
        receipt = writer.close()
        packed = stream.getvalue()
        first_depth = next(n for n in access.depth_cache)
        try:
            access._raw(output/'outside'/first_depth)
        except ValueError:
            pass
        else:
            raise AssertionError('DEPTH_CACHE_BYPASSED_RECORD_SCOPE')
        writer.poisoned = True
        try:
            access._raw(output/first_depth)
        except ValueError:
            pass
        else:
            raise AssertionError('DEPTH_CACHE_BYPASSED_POISONED_WRITER')
        writer.poisoned = False
    reader = Reader(io.BytesIO(packed), byte_cap=CAP)
    independent = DepthWireRecords(output, reader, **options)
    report = independent.verify_all(output)
    depth_names = []
    for name, raw in expected.items():
        assert independent._raw(output/name) == raw
        if name.endswith('.npz'):
            depth_names.append(name)
            with independent.load_npz(output/name) as recovered:
                with np.load(io.BytesIO(raw), allow_pickle=False) as original:
                    assert recovered['depth'].tobytes() == original['depth'].tobytes()
                limited = np.clip(recovered['depth'], 0., 5.)
                measured = np.asarray([float(limited[row-3:row+4,col:col+8].mean())/5.
                                       for row in (19,32,44) for col in range(0,64,8)],
                                      dtype=np.float32)
                packet = json.loads(expected[name.replace('.npz','.json')])['packet']
                assert np.array_equal(measured, np.asarray(packet['depth24'], np.float32))
    assert len(depth_names) == 168 and report['records'] == 2348
    codecs = defaultdict(int)
    for name in depth_names:
        codec = FRAME_HEADER.unpack_from(reader.read(name), len(FRAME_MAGIC))[0]
        codecs[codec] += 1
    delta_name = next(n for n in depth_names
                      if FRAME_HEADER.unpack_from(reader.read(n),len(FRAME_MAGIC))[0] == 2)
    delta = reader.read(delta_name)
    digest_offset = len(FRAME_MAGIC)+struct.calcsize('<BII32s')
    changed = bytearray(delta)
    changed[digest_offset] ^= 1
    negatives = [('truncated', delta_name, delta[:-1]),
                 ('trailing', delta_name, delta+b'x'),
                 ('wrong_predecessor_sha', delta_name, bytes(changed)),
                 ('cross_group_reference', 'SCCR_DEPTH_000000.npz', delta)]
    for label, name, damaged in negatives:
        try:
            decode_frame(np, name, damaged, expected.__getitem__)
        except ValueError:
            continue
        raise AssertionError('DEPTH_REFERENCE_ACCEPTED_'+label)
    # A readable but noncanonical original ZIP must survive the raw path.
    original = expected[depth_names[0]]
    with io.BytesIO(original) as stream:
        with zipfile.ZipFile(stream,'a') as archive:
            archive.comment = b'original retained ZIP metadata'
        noncanonical = stream.getvalue()
    saved = encode_frame(np, 'SCCR_DEPTH_000000.npz', noncanonical,
                         expected.__getitem__)
    assert FRAME_HEADER.unpack_from(saved,len(FRAME_MAGIC))[0] == 0
    assert decode_frame(np, 'SCCR_DEPTH_000000.npz', saved,
                        expected.__getitem__) == noncanonical
    with io.BytesIO() as stream:
        with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('depth.npy', b'\0'*(MAX_NPZ+1))
        oversized = stream.getvalue()
    class NoArrayAllocation:
        @staticmethod
        def load(*args, **kwargs):
            raise AssertionError('NPZ_EXPANDED_BEFORE_SIZE_ADMISSION')
    try:
        frame_array(NoArrayAllocation, oversized)
    except ValueError as error:
        assert str(error) == 'DEPTH_REFERENCE_INFLATED_NPZ_BOUND'
    else:
        raise AssertionError('DEPTH_REFERENCE_ACCEPTED_OVERSIZE_NPZ')
    disk = None
    if disk_output is not None:
        target = Path(disk_output).absolute()
        if (target.parent != ROOT/'runs/manual_four_lane_depth_records'
                or target.name not in {'capture', 'capture_full_hold'}
                or not target.is_dir() or target.resolve() != target):
            raise ValueError('DEPTH_TYPED_DISK_TEST_SCOPE')
        debits = []
        cap = 16*1024**2  # Includes Writer's separate 4 MiB final-batch hold.
        def charge(path, size):
            assert path == target/'BATCH_RECORDS.bin'
            if sum(debits)+size > cap:
                raise ValueError('DEPTH_TYPED_DISK_CAPTURE_LIMIT')
            debits.append(size)
        disk_options = dict(options)
        numpy = disk_options.pop('numpy')
        with OutputBoundary(target, charge):
            with depth_capture(target, numpy=numpy, byte_cap=cap,
                               **disk_options) as records:
                for _, group in sorted(groups.items()):
                    for name, raw in sorted(group.items()):
                        if name.endswith('.json'):
                            records.write_json(target/name, json.loads(raw))
                        else:
                            with np.load(io.BytesIO(raw), allow_pickle=False) as array:
                                records.write_depth(target/name, {'depth':array['depth']}, np)
                    records.writer.flush()
                disk_receipt = records.writer.close()
        with depth_audit(target, numpy=numpy, byte_cap=cap,
                         **disk_options) as records:
            disk_report = records.verify_all(target)
            for name, raw in expected.items():
                assert records._raw(target/name) == raw
        path = target/'BATCH_RECORDS.bin'
        raw = path.read_bytes()
        assert raw == packed and debits[0] == 8192 and sum(debits) == len(raw)+8192
        assert len(list(target.iterdir())) == 1 and path.stat().st_blocks*512 <= cap
        disk = dict(receipt=disk_receipt, independent=disk_report,
                    sha256=sha256(raw).hexdigest(), charged_bytes=sum(debits),
                    allocated_bytes=path.stat().st_blocks*512, original_output_boundary=True,
                    complete_member_bytes_restored=2348, physical_file_count=1)
    bound = len(FRAME_MAGIC)+FRAME_HEADER.size+MAX_NPZ
    return dict(scope='INCREMENTAL_LOSSLESS_DEPTH_AND_WIRE_TYPED_ACCESS',
                receipt=receipt, independent=report, all_logical_bytes_exact=len(expected),
                all_original_npz_bytes_exact=len(depth_names), codecs=dict(codecs),
                independent_saved_depth24_frames=len(depth_names),
                cache_limit_frames=32, reference_negative_cases=[x[0] for x in negatives],
                noncanonical_original_zip_preserved=True,
                zip_inflation_refused_before_array_allocation=True,
                foreign_path_and_poisoned_writer_cache_refused=True,
                intercepted_disk_capture=disk,
                batch_bytes=len(packed), baseline_wire_batch_bytes=5564961,
                observed_bytes_saved=5564961-len(packed),
                raw_fallback_frame_bound=bound,
                raw_fallback_depth_11520_bound=11520*bound,
                fixed_stop_depth_bound=recorded_frame_bound(2400),
                formal60000_depth_bound=recorded_frame_bound(60000),
                original_uncommitted_members_retained=missing,
                candidate_writer_connected=True, fresh_source_qualified=False,
                complete_production_capacity_qualified=False,
                actual_native=0, replay_native=0, solver_calls=0,
                scientific_audits=0, new_formal_starts=0)


if __name__ == '__main__':
    import sys

    value = run_depth(*sys.argv[2:]) if sys.argv[1:2] == ['depth'] else run(*sys.argv[1:])
    print(json.dumps(value, sort_keys=True))
