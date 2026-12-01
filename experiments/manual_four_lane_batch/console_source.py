"""Exact source overlays selecting the quota-bound console on a fresh freeze."""

from hashlib import sha256
from pathlib import Path

from experiments.manual_four_lane import client_source


ROOT = Path(__file__).resolve().parent.parent/'manual_four_lane'
FROZEN = {
    'filter_client.py': '426bf518420ae6485ee612b33b0143edb097cc3463f4aaa8840d549312b6d666',
    'audit_console.py': '88dc4ad8d0e21ad6a18e785e603c6e375062d6aeb497a2f1cc095fd7909fae8d',
    'client_source.py': 'bcf2c172c86e542534729403628975b7391b86b39c7d54223b60666a7261e90b',
}
MAX_PROTOCOL_LINE = 2*1024**2


def pinned(name):
    data = (ROOT/name).read_bytes()
    if sha256(data).hexdigest() != FROZEN[name]:
        raise ValueError('FROZEN_CONSOLE_ENTRY_CHANGED:' + name)
    return data


def client_body():
    pinned('client_source.py')
    raw = client_source.body()
    change = client_source.replace
    raw = change(raw,
                 b";assert self.log_bytes<=32*1024**2,'FILTER_NATIVE_CONSOLE_STREAM_CAP';",
                 b';')
    line = b"     line,_,rest=buf.partition(b'\\n');buf[:]=rest"
    limit = str(MAX_PROTOCOL_LINE).encode()
    raw = change(raw, line, line+b"\n     if len(line)>"+limit+
                 b":raise ValueError('FILTER_SINGLE_PROTOCOL_LINE_LIMIT')")
    raw = change(raw, b"  raise TimeoutError('FILTER_NATIVE_REPLY_TIME_LIMIT')",
                 b"    if len(buf)>"+limit+b":raise ValueError('FILTER_PARTIAL_PROTOCOL_LINE_LIMIT')\n"
                 b"  raise TimeoutError('FILTER_NATIVE_REPLY_TIME_LIMIT')")
    compile(raw, str(ROOT/'client_source.py') + ':client', 'exec', dont_inherit=True)
    return raw


def factory_body():
    raw = client_source.replace(
        pinned('filter_client.py'),
        b'from experiments.manual_four_lane.client_source import body\n'
        b'from experiments.v2334_four_lane_io.console import Journal, QuotaFile, reserve',
        b'from experiments.manual_four_lane_batch.console_source import client_body as body\n'
        b'from experiments.manual_four_lane_batch.console_budget import Journal\n'
        b'from experiments.manual_four_lane_batch.large_console import QuotaFile, reserve')
    raw = client_source.replace(raw,b'journal = Journal(stream, sync=stream.sync)',
                               b'journal = Journal(stream, sync=stream.sync, stored_cap=stream.file_cap)')
    compile(raw, str(ROOT/'filter_client.py'), 'exec', dont_inherit=True)
    return raw


def audit_body():
    raw = client_source.replace(
        pinned('audit_console.py'),
        b'from experiments.v2334_four_lane_io.console import MAX_FILE_BYTES, reads',
        b'from experiments.manual_four_lane_batch.console_budget import MAX_FILE_BYTES, reads')
    raw = client_source.replace(raw, b" report = meta['lossless_journal']",
                                b" report = meta['lossless_journal']\n"
                                b" if report['format']!='PHLOG02':"
                                b"raise ValueError('FILTER_CONSOLE_SELECTED_LAYOUT')")
    compile(raw, str(ROOT/'audit_console.py'), 'exec', dont_inherit=True)
    return raw
