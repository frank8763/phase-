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


if __name__ == '__main__':
    import sys

    print(json.dumps(run(*sys.argv[1:]), sort_keys=True))
