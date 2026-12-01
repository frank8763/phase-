"""Verify the actual PRIEST sandbox and lock transfer in the detached service."""

import json
import os
from pathlib import Path
import subprocess
import sys


REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0,str(REPO))
UNIT = 'phase-priest-departure-isolation-profile-20261201.service'


def worker(host_network, output):
    from experiments.v2334_four_lane_io.entry_support import receive, verify
    locks, ack = receive('PRIEST')
    try:
        verify(locks)
        source_ro = bool(os.statvfs(REPO).f_flag & os.ST_RDONLY)
        network = os.stat('/proc/self/ns/net').st_ino != host_network
        if not source_ro or not network or os.statvfs(output).f_flag & os.ST_RDONLY:
            raise ValueError('PRIEST_DEPARTURE_SANDBOX_BOUNDARY')
        print(json.dumps(dict(passed=True,cpu=ack['actual_cpu'],two_locks=len(locks)==2,
              separate_network_namespace=network,source_mount_read_only=source_ro,
              output_mount_writable=True,model_calls=0,vehicle_steps=0)),flush=True)
    finally:
        for fd in locks:
            os.close(fd)


def run(parent):
    from experiments.manual_dec01_remaining.departure_supervisor import require_service
    from experiments.manual_four_lane.publish_initializer_inputs import enc, save
    from experiments.v2302_integrated_psf_capability.assembly import namespace
    from experiments.v2334_four_lane_io.entry_support import Group

    require_service(UNIT)
    output = parent/('profile_isolation_probe_'+os.environ['INVOCATION_ID'])
    output.mkdir(exist_ok=False)
    host_network = os.stat('/proc/self/ns/net').st_ino
    group = Group()
    child = None
    try:
        command = ['taskset','-c','3','nice','-n','19',*namespace(REPO,Path(__file__).resolve(),output),
                    'worker',str(host_network),str(output)]
        child = subprocess.Popen(command,cwd=REPO,stdin=group.endpoint('PRIEST'),stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE,start_new_session=True)
        try:
            group.attach('PRIEST',child)
        except OSError as error:
            _, stderr = child.communicate(timeout=5)
            raise RuntimeError(stderr.decode(errors='replace')) from error
        stdout, stderr = child.communicate(timeout=10)
        if child.returncode or stderr:
            raise RuntimeError(stderr.decode(errors='replace'))
        result = json.loads(stdout)
        save(parent/'PROFILE_ISOLATION_RESULT.json',enc(dict(result,service=UNIT,
             apparmor=Path('/proc/self/attr/current').read_text().strip())))
        print(stdout.decode().strip(),flush=True)
    finally:
        if child is not None and child.poll() is None:
            child.kill()
            child.wait(timeout=5)
        for a, b in group.pending.values():
            a.close()
            b.close()
        group.pending.clear()
        group.close()


if __name__ == '__main__':
    if sys.argv[1] == 'worker':
        worker(int(sys.argv[2]),Path(sys.argv[3]))
    else:
        run(Path(sys.argv[1]).absolute())
