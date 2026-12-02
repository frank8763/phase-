"""Archive the stopped December 2 batch using existing evidence only."""
import json
from pathlib import Path
import os
import subprocess
import sys
import time

from experiments.manual_dec01_remaining import afternoon_formal
from experiments.manual_dec01_remaining.recover_publication import publish_fresh
from experiments.manual_dec02_monitor.verify_formal import recorded, verify
from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.v2334_four_lane_io.entry_support import Group

R = transport.R
BATCH = R/'runs/manual_dec02_batch'
DOC = R/'docs/PHASE_STOP_REVIEW_20261202.md'
TARGETS = {'SCCR': 'batch02_01', 'PCBF': 'batch02_01', 'PSF': 'batch02_02'}


def read(path):
    return json.loads(path.read_bytes())


def save_same(path, data):
    if path.exists():
        if path.is_symlink() or path.read_bytes() != data:
            raise ValueError('Existing evidence differs: '+str(path))
    else:
        save(path, data)


def enable_transport():
    # The legacy publisher expects a JSON 404 body. Use the actual HTTP status
    # even when a proxy returns an empty or non-JSON error body.
    original_run = transport.run
    original_api = transport.api
    gh = str(transport.GH)
    def run(args, **kw):
        if len(args) == 3 and list(args[:2]) == [gh, 'api'] and '/releases/tags/' in args[2] and kw.get('check') is False:
            for attempt in range(3):
                url = args[2]+'?phase_check='+str(time.time_ns())
                response = original_run([gh, 'api', '--include', url], check=False, timeout=15)
                status = response.stdout.splitlines()[:1]
                fields = status[0].split() if status else []
                if fields[:1] and fields[0].startswith(b'HTTP/') and len(fields)>1:
                    if response.returncode and fields[1] == b'404':
                        return subprocess.CompletedProcess(args, response.returncode, b'{"status":"404"}', response.stderr)
                    if fields[1] == b'200' or fields[1] == b'403':
                        raise RuntimeError('Release preflight: '+fields[1].decode())
                time.sleep(attempt+1)
            raise RuntimeError('Unable to verify release tag absence over HTTP')
        return original_run(args, **kw)
    def api(route, *, value=None):
        if value is not None:
            return original_api(route, value=value)
        sep='&' if '?' in route else '?'
        return transport.readonly(lambda: original_api(route+sep+'phase_check='+str(time.time_ns())), [])
    transport.run = run
    transport.api = api


def formal(method):
    # Re-evaluate original classification, byte-compare existing reports, and
    # use the batch registry in the already frozen private source view.
    from experiments.manual_dec01_memory import night
    task = TARGETS[method]
    root = R/'runs'/('manual_dec02_batch_'+method.lower())
    owner = root/'assignments'/method/task
    assert night.BY_ROOT[root.name] == method and task in night.IDS
    raw = recorded(owner/'actual', read(owner/'actual/RESULT.json'))
    assert raw['independent_audit'] and raw['bad_contacts'] == 0
    afternoon_formal.save = save_same
    if not (owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').exists():
        afternoon_formal.close(root, method, task)
    verification = verify(owner)
    assert verification['raw_record'] == raw
    save_same(owner/'POST_ARCHIVE_VERIFICATION.json', enc(verification))
    return verification['release']


def priest():
    root = R/'runs/manual_dec02_batch_priest'
    scope = root.with_name(root.name+'_qualification_failure_sync')
    if (scope/'REMOTE_CLOSURE.json').exists():
        return read(scope/'REMOTE_CLOSURE.json')['release_id']
    failure = root/'NIGHT_QUALIFICATION.json'
    stop = root/'ROUND_RESULT.json'
    assert read(failure)['passed'] is False and read(stop)['actual_native'] == 2200
    report = read(root/'qualification/PRIEST/actual/RESULT.json')
    assert report['own_replay_native'] == 2200 and report['independent_audit']['passed']
    code = [failure, stop, root/'qualification/PRIEST/COMPLETION.json', Path(__file__).resolve()]
    paths = [p for p in (root/'qualification/PRIEST').rglob('*') if p.is_file() and not p.is_symlink() and not {'cache','analytical_cache','tmp','__pycache__'}.intersection(p.relative_to(root).parts)]
    paths += [root/'SOURCE_FREEZE.json', root/'ACTUAL_INPUT_RECOVERY.json', BATCH/'parallel_qualify_PRIEST.bin', BATCH/'parallel_failure_PRIEST.bin']
    names = lambda files: sorted({str(p.relative_to(R)) for p in files})
    proof = publish_fresh(root=scope,tag='phase-dec02-batch-priest-qualification-failure',code=names(code),members=names(code+paths),summary=dict(snapshot_sha256=read(stop)['snapshot_sha256'],commit_message='Preserve PRIEST fixed-stop records and qualification failure',release_name='PRIEST stopped batch qualification',release_body='Complete recorded fixed stop and preserved failed admission. No formal PRIEST assignment started.'))
    return proof['release_id']


if __name__ == '__main__':
    if os.sched_getaffinity(0) != {5} or not (BATCH/'BATCH_COMPLETION.json').is_file():
        raise RuntimeError('Stopped Phase batch and CPU5 required')
    Group().close()
    enable_transport()
    for method in sys.argv[1:]:
        print(method, priest() if method == 'PRIEST' else formal(method), flush=True)
