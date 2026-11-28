"""Actual readonly kernel/transport probe only, no controller or numerical imports."""
import errno,hashlib,json,os,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2]
sentinel=R/'runs/v2152_weekend_research_program/V2241_IO_FIXTURE/SENTINEL.txt'
before=sentinel.read_bytes();denied=None
try:
    with sentinel.open('wb')as f:f.write(b'WOULD_BE_INVALID')
except OSError as error:denied=error.errno
assert denied in (errno.EROFS,errno.EACCES)and sentinel.read_bytes()==before
scratch=Path('/tmp/V2241_OWN_SCRATCH');scratch.write_bytes(b'bounded tmpfs IO');assert scratch.read_bytes()==b'bounded tmpfs IO'
for prefix in ('numpy','scipy','mujoco','torch','jax'):
    assert not any(k==prefix or k.startswith(prefix+'.')for k in sys.modules)
facts=dict(explicit_IO_probe_not_filter_worker=True,persistent_write_denied_errno=denied,tmpfs_write_succeeded=True,
    sentinel_SHA256=hashlib.sha256(before).hexdigest(),affinity=sorted(os.sched_getaffinity(0)),nice=os.getpriority(os.PRIO_PROCESS,0),
    numerical_or_model_modules_loaded=False,pid_in_namespace=os.getpid())
count=0
for raw in iter(lambda:sys.stdin.buffer.readline(1024**2+1),b''):
    assert len(raw)<=1024**2 and raw.endswith(b'\n')and count<2
    value=json.loads(raw);ack=dict(sequence=count,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    if value.get('deliberately_wrong_ack'):ack['sha256']='0'*64
    print('FILTER_REPLY '+json.dumps(dict(transport_ack=ack,probe=facts,echo=value)),flush=True);count+=1
print('FILTER_CLOSED '+json.dumps(dict(probe_only=True,frames=count)),flush=True)
