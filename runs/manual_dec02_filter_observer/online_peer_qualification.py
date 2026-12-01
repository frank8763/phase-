"""One real saved request per filter through the production optimizer loop."""

import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import time


R = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASE = R/'experiments/v2271_joined_initializer_recording_driver'
SOURCE = R/'runs/manual_online_peer_source'
UNIFIED = R/'runs'/('manual_four_lane_production_wire' if os.environ.get('PHASE_UNIFIED_PSF_ROOT')=='wire' else 'manual_four_lane_production')
MAX_BYTES = 1024**2
LATEST = 1796027400


def read(path):
    return json.loads(path.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(method, source):
    from experiments.manual_four_lane.source_snapshot import load_snapshot
    from experiments.v2333_manual_four_cpu.resource_policy import install
    from experiments.manual_four_lane.native_affinity import install as seal

    if method not in ('PSF', 'PCBF'):
        raise ValueError('ONE_VALID_FILTER_LANE_REQUIRED')
    install(method)
    seal()
    index = source/'FROZEN_SOURCE_INPUTS.json.gz'
    snapshot = load_snapshot(index)
    recovery = read(source/'ACTUAL_INPUT_RECOVERY.json')
    batch = snapshot.get('capture_layout') == 'PHREC1_BATCH'
    if batch:
        expected_scope = 'FRESH_BATCH_FILTER_PEER_ONLY' if source.name=='manual_dec01_online_filters' else 'UNIFIED_BATCH_PRODUCTION_CANDIDATE'
    else:
        expected_scope = ('UNIFIED_PSF_PRODUCTION_CANDIDATE' if source==UNIFIED
                          else 'ONE_SAVED_REQUEST_PRODUCTION_FILTER_PEER_QUALIFICATION')
    if (snapshot['scope'] != expected_scope
            or recovery['snapshot_sha256'] != sha(index.read_bytes())
            or not recovery['every_actual_remote_block_member_whole_index_SHA']):
        raise ValueError('FRESH_ONLINE_PEER_SOURCE_MUST_BE_RECOVERED')
    files = snapshot['files']
    for name, digest in files.items():
        if sha((R/name).read_bytes()) != digest:
            raise ValueError('PEER_SOURCE_CHANGED:'+name)
    auth_path = source/'QUALIFICATION_AUTHORIZATION.json'
    authority = read(auth_path)
    latest = 1796032800 if source==UNIFIED else LATEST
    if batch:
        from experiments.manual_four_lane_batch.qualification import CLOSE, CUTOFF
        if (authority.get('scope') != 'ONE_BATCH_ONLINE_REQUEST_PER_FILTER'
                or method not in authority.get('methods', [])
                or authority.get('new_start_cutoff') != CUTOFF
                or authority.get('latest_close') != CLOSE):
            raise ValueError('EXPLICIT_FRESH_BATCH_ONLINE_QUALIFICATION_REQUIRED')
        latest = CLOSE
        for name in (authority['inputs'][method], authority['comparators'][method]):
            path = R/name
            if (not path.is_relative_to(R/'runs') or path.resolve() != path
                    or files.get(name) != sha(path.read_bytes())):
                raise ValueError('BATCH_ONLINE_COMPARATOR_NOT_FROZEN')
    if (files[str(auth_path.relative_to(R))] != sha(auth_path.read_bytes())
            or authority['physical_authority'] is not False
            or authority['maximum_queries_per_lane'] != 1 or authority['latest_close'] != latest
            or (source==UNIFIED and method!='PSF')):
        raise ValueError('ONE_NO_PLANT_QUERY_AUTHORITY_REQUIRED')
    own = source/('online_qualification' if batch or source==UNIFIED else 'qualification')/method
    window = read(own/'WINDOW.json')
    once = read(own/'ONCE.json')
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    if (once['attempts'] != 1 or once['method'] != method or once['boot_id'] != window['boot_id']
            or window['boot_id'] != boot or once['snapshot_sha256'] != recovery['snapshot_sha256']
            or not 0 < window['absolute_deadline_unix']-time.time() <= 180
            or not 0 < window['hard_stop_monotonic']-time.monotonic() <= 180
            or window['absolute_deadline_unix'] > latest
            or (batch and once['created_unix'] >= authority['new_start_cutoff'])):
        raise ValueError('EXACT_180_SECOND_ONLINE_QUALIFICATION_REQUIRED')
    sys.path[:0] = [str(HERE), str(BASE), str(R)]
    os.environ.update(PHASE_FILTER_METHOD=method, PHASE_TASK_ID='common_01')
    import context

    context.SOURCE = source
    context.O = own
    context.CAPTURE_LAYOUT = 'PHREC1_BATCH' if batch else 'PHREC1'
    def safe_path(path):
        p = Path(path).absolute()
        if not p.is_relative_to(R) or '..' in p.parts:
            raise ValueError('PEER_INPUT_OUTSIDE_PHASE')
        for q in (p, *p.parents):
            if q == R.parent:
                break
            if q.is_symlink():
                row = snapshot['aliases'][str(q.relative_to(R))]
                if os.readlink(q) != row['link'] or q.resolve() != R/row['target'] or sha(q.read_bytes()) != row['sha256']:
                    raise ValueError('PEER_FROZEN_ALIAS_CHANGED')
        return p
    context.safe_path = safe_path
    from experiments.v2302_integrated_psf_capability.guard import check_external
    check_external(context, files)
    frame = read(R/authority['inputs'][method])
    fixed_stop_binding = None
    if batch:
        from experiments.manual_four_lane_batch.online_frame import load_fixed_stop_frame
        origin_root = source
        origin_snapshot, origin_recovery = snapshot, recovery
        if snapshot['scope'] == 'FRESH_BATCH_FILTER_PEER_ONLY':
            from experiments.manual_four_lane_batch.online_frame import origin_inputs
            origin_root = R/authority['fixed_stop_origin_source']
            for path in origin_inputs(origin_root, method):
                if files.get(str(path.relative_to(R))) != sha(path.read_bytes()):
                    raise ValueError('BATCH_ONLINE_FIXED_STOP_INPUT_NOT_FROZEN')
            origin_snapshot = load_snapshot(origin_root/'FROZEN_SOURCE_INPUTS.json.gz')
            origin_recovery = read(origin_root/'ACTUAL_INPUT_RECOVERY.json')
        frame, fixed_stop_binding = load_fixed_stop_frame(
            origin_root, method, snapshot=origin_snapshot, recovery=origin_recovery)
    elif source==UNIFIED:
        fixed = source/'qualification'/method
        completed = read(fixed/'COMPLETION.json')
        fixed_result = fixed/'actual/RESULT.json'
        if (not completed['closed'] or not completed['passed']
                or completed['result_sha256']!=sha(fixed_result.read_bytes())
                or read(fixed/'ONCE.json')['snapshot_sha256']!=recovery['snapshot_sha256']
                or not read(fixed_result)['independent_audit']['shared_sensor_audit']['frames']):
            raise ValueError('FRESH_FIXED_STOP_SENSOR_AUDIT_REQUIRED')
        frame = context.read(fixed/'actual/FILTER_QUERY_0000_INPUT.json')
    from experiments.manual_four_lane.method_artifacts import verify_shared_frame
    verify_shared_frame(frame, files)
    limits = dict(window, maximum_queries=1, run_id=frame['current']['run_id'],
                  first_input_sha256=frame['current']['input_sha256'])
    return context, files, authority, frame, limits, recovery, fixed_stop_binding


def child(method, source):
    context, files, _, _, limits, _, _ = bind(method, source)
    from experiments.manual_four_lane.worker import serve
    serve(context, files, limits)


def owner(method, source):
    from experiments.v2334_four_lane_io.entry_support import receive, verify
    from experiments.v2334_four_lane_io.console import Journal, reads
    from experiments.manual_four_lane.channel import FrameChannel
    from experiments.manual_four_lane.group_owner import save
    from experiments.manual_four_lane import peer

    fds, ack = receive(method)
    process = None
    with selectors.DefaultSelector() as selector:
        try:
            c, files, auth, frame, limits, recovery, fixed_stop_binding = bind(method, source)
            verify(fds)
            out = c.O/'actual'
            namespace = c.load('qualified_peer_namespace', BASE/'native_namespace.py')
            argv = peer.command(namespace, out)
            argv[-1:] = [str(Path(__file__).absolute()), method, '--child']
            if c.CAPTURE_LAYOUT == 'PHREC1_BATCH':
                argv.append('--batch')
                from experiments.manual_four_lane_batch.console_budget import Journal, reads
            elif source==UNIFIED:
                argv.append('--unified')
            channel = FrameChannel(maximum_frames=1)
            try:
                process = subprocess.Popen(argv, cwd=R, stdin=channel.child, stdout=subprocess.PIPE,
                                           stderr=subprocess.PIPE, start_new_session=True)
                channel.detach_child_endpoint()
                transport = channel.send(frame)
                text = [bytearray(), bytearray()]
                for i, stream in enumerate((process.stdout, process.stderr)):
                    selector.register(stream, selectors.EVENT_READ, i)
                answered = False
                with (out/'PEER_CONSOLE.phlog').open('xb') as stream:
                    journal = Journal(stream)
                    while selector.get_map():
                        if time.monotonic() >= limits['hard_stop_monotonic'] or time.time() >= limits['absolute_deadline_unix']:
                            raise TimeoutError('SINGLE_FILTER_PEER_WINDOW')
                        for key, _ in selector.select(.2):
                            limit = min(journal.next_read_limit, MAX_BYTES-journal.total+1)
                            if limit == 0:
                                raise ValueError('SINGLE_FILTER_CONSOLE_CAPACITY_UNREAD_UNKNOWN')
                            raw = os.read(key.fileobj.fileno(), limit)
                            if not raw:
                                selector.unregister(key.fileobj)
                                continue
                            if journal.total+len(raw)>MAX_BYTES:
                                raise ValueError('SINGLE_FILTER_PEER_OUTPUT_BOUND')
                            journal.append(key.data, raw)
                            text[key.data].extend(raw)
                            if not answered and text[0].startswith(b'FILTER_REPLY ') and b'\n' in text[0]:
                                reply_line = text[0].split(b'\n', 1)[0]
                                reply = json.loads(reply_line[len(b'FILTER_REPLY '):])
                                channel.acknowledge(reply['transport_ack'])
                                channel.finish_input()
                                answered = True
                    receipt = journal.close()
                with (out/'PEER_CONSOLE.phlog').open('rb') as stream:
                    restored = [bytearray(), bytearray()]
                    for stream_id, raw in reads(stream):
                        restored[stream_id].extend(raw)
                    if restored != text:
                        raise ValueError('QUALIFICATION_CONSOLE_READBACK_MISMATCH')
                if process.wait(timeout=5) != 0 or not answered or text[1]:
                    raise ValueError('FILTER_WORKER_FAILED_TO_CLOSE:'+text[1].decode(errors='replace')[-1200:])
                answer_lines = text[0].splitlines()
                if len(answer_lines) != 2 or not answer_lines[-1].startswith(b'FILTER_CLOSED '):
                    raise ValueError('SINGLE_REPLY_AND_CLOSE_REQUIRED')
                closed = json.loads(answer_lines[-1][len(b'FILTER_CLOSED '):])
                result = reply['answer']
                evidence = read(R/auth['comparators'][method])
                reference = read(R/auth['inputs'][method])['request']
                request = frame['request']
                # The fresh receipt and episode legitimately have different hashes.
                # Compare the solver's complete mathematical input and output.
                equal_math = (request['case']==reference['case'] and request['public_known']==reference['public_known']
                              and result['numerical']==evidence['numerical'])
                passed = (
                    closed['optimizer_calls'] == 1 and closed['all_source_SHA_after']
                    and closed['models'] == 0 and result['physical_authority'] is False
                    and result['proposal']['actual_execution_permitted'] is False
                    and equal_math
                    and result['proposal']['raw_request'] == evidence['numerical']['commands'][0]
                )
                verify(fds)
                record = dict(passed=passed, method=method, actual_input=transport,
                              reply=reply, closed=closed, console=receipt, owner=ack, actual_recovery=recovery,
                              original_saved_numerical_answer_equal=passed, new_physical_steps=0, formal48=0)
                if fixed_stop_binding is not None:
                    record['fixed_stop_origin'] = fixed_stop_binding
                    record['fixed_stop_origin_same_snapshot'] = (
                        fixed_stop_binding['snapshot_sha256'] == recovery['snapshot_sha256'])
                if c.CAPTURE_LAYOUT == 'PHREC1_BATCH':
                    record['snapshot_sha256']=recovery['snapshot_sha256']
                save(out/'RESULT.json', record, exclusive=True)
                return int(not passed)
            finally:
                channel.close()
        finally:
            if process is not None and process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
            for fd in fds:
                os.close(fd)


if __name__ == '__main__':
    sys.path.insert(0, str(R))
    args = sys.argv[1:]
    source = UNIFIED if '--unified' in args else SOURCE
    if '--batch' in args:
        if '--unified' in args:
            raise ValueError('EXACTLY_ONE_ONLINE_SOURCE_SELECTION')
        from experiments.manual_four_lane_batch.qualification import ROOT as batch_source
        if batch_source == R/'runs/manual_dec01_four_lane':
            raise ValueError('EXPLICIT_FRESH_BATCH_SOURCE_SELECTION')
        source = batch_source
        args.remove('--batch')
    elif source==UNIFIED:
        args.remove('--unified')
    if len(args)==2 and args[1]=='--child':
        child(args[0], source)
    elif len(args)==1:
        raise SystemExit(owner(args[0], source))
    else:
        raise ValueError('EXACT_QUALIFICATION_ENTRY_REQUIRED')
