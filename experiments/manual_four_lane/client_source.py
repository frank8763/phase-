"""Complete console/client join; returns source, never starts a worker.

Start with the corrected peer-overlay client, so the context correction is
not lost while applying the newly approved console layout. All original
solver/channel/acknowledgement equations remain in the returned full client.
"""
import hashlib
from pathlib import Path

R = Path(__file__).resolve().parents[2]


def replace(raw, old, new):
    if raw.count(old) != 1:
        raise ValueError('EXACT_MANUAL_CLIENT_SEAM_CHANGED:'+old[:60].decode())
    return raw.replace(old, new, 1)


def body():
    from experiments.v2302_integrated_psf_capability.peer_overlay import client_source
    raw = client_source()
    raw = replace(raw,
        b'from experiments.v2302_integrated_psf_capability import peer_overlay as peer',
        b'from experiments.manual_four_lane import peer as peer')
    raw = replace(raw, b' def __init__(self,save,frame):\n',
                  b' def __init__(self,save,frame,*,console):\n  self.console=console\n')
    raw = replace(raw, b'channel.FrameChannel(maximum_frames=100)',
                  b'channel.FrameChannel(maximum_frames=11520)')
    raw = replace(raw, b'and self.calls<100,', b'and self.calls<11520,')
    if raw.count(b"run_id=frame['current']['run_id']") != 1:
        raise ValueError('ORIGINAL_CLIENT_EPISODE_BINDING_CHANGED')
    raw = replace(raw, b"channel=load('FILTER_owned_bounded_stream',C/'channel.py')",
                  b"channel=load('FILTER_owned_bounded_stream',R/'experiments/manual_four_lane/channel.py')")
    raw = replace(raw, b"cmd=['taskset','-c','6',", b"cmd=['taskset','-c',str(peer.cpu()),")
    raw = replace(raw, b'CPU=6,all_repo_runs_readonly=True',
                  b'CPU=peer.cpu(),all_repo_runs_readonly=True')
    raw = replace(raw, b'    data=os.read(key.fileobj.fileno(),16384)',
                  b"    limit=self.console.next_read_limit\n"
                  b"    if limit==0:raise ValueError('CONSOLE_LIMIT_BEFORE_READ_UNREAD_UNKNOWN')\n"
                  b'    data=os.read(key.fileobj.fileno(),limit)')
    raw = replace(raw,
        b"self.save(f'FILTER_CONSOLE_CHUNK_{self.log_chunks:06d}.json',dict(hex=data.hex(),stream_fd=key.fileobj.fileno()))",
        b'self.console.append(0 if key.fileobj is self.p.stdout else 1,data)')
    raw = replace(raw,
        b'dict(lossless_packed_chunks=self.log_chunks,bytes=self.log_bytes,sha256=self.log_digest.hexdigest(),returncode=self.p.returncode,queries=self.calls,identity=self.identity)',
        b'dict(lossless_journal=self.console.close(),original_reads=self.log_chunks,bytes=self.log_bytes,sha256=self.log_digest.hexdigest(),returncode=self.p.returncode,queries=self.calls,identity=self.identity,streams_reached_EOF=not bool(self.sel.get_map()))')
    # The original close stopped reading at FILTER_CLOSED, possibly leaving
    # later stdout/stderr unread. Drain both to EOF within the SAME 30s close
    # budget; append exact bytes before closing the journal. An exception
    # leaves completeness false and is retained as a close failure.
    raw = replace(raw,
        b"answer=self.wait('FILTER_CLOSED ',30);self.save('FILTER_NATIVE_CLOSED.json',answer);self.p.wait(timeout=5)",
        b"close_end=time.monotonic()+30\n"
        b"   answer=self.wait('FILTER_CLOSED ',max(.01,close_end-time.monotonic()))\n"
        b"   peer.drain(self,close_end)\n"
        b"   self.save('FILTER_NATIVE_CLOSED.json',answer);self.p.wait(timeout=max(.01,close_end-time.monotonic()))")
    # Snapshot completeness before closing the selector; querying a closed
    # selector is not a reliable EOF observation.
    raw = replace(raw, b'self.channel.close();self.sel.close();self.save(',
                  b'self.channel.close();streams_eof=not bool(self.sel.get_map());self.sel.close();self.save(')
    raw = replace(raw, b'streams_reached_EOF=not bool(self.sel.get_map())', b'streams_reached_EOF=streams_eof')
    compile(raw, str(Path(__file__).absolute())+':client', 'exec', dont_inherit=True)
    return raw


def receipt():
    raw = body()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                corrected_peer_overlay_retained=True, maximum_frames=11520,
                lossless_console=True, drain_to_EOF=True, runtime_admitted=False)
