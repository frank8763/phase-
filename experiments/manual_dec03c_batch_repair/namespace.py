"""A recoverable private source view for the newly authorized batch."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from experiments.manual_dec03c_batch_repair import changes

R = changes.REPO
HERE = Path(__file__).resolve().parent
OUT = R/'runs/manual_dec03c_batch'
MANIFEST = OUT/'SOURCE_VIEW.json'
UNIT = 'phase-dec03c-batch.service'


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def save(path, raw):
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def prepare():
    assert os.sched_getaffinity(0) == {5} and not OUT.exists()
    OUT.mkdir()
    raw = changes.bodies()
    name = 'experiments/manual_four_lane/group_owner.py'
    body = (R/name).read_bytes()
    old = b" for path in sorted((R/'runs').glob(f'*/assignments/{method}/{assignment}/PILOT_ONCE_CLAIM.json')):"
    new = b" for path in sorted((R/'runs').glob(f'manual_dec03c_batch_* /assignments/{method}/{assignment}/PILOT_ONCE_CLAIM.json')):".replace(b'_* /',b'_*/')
    if body.count(old) != 1: raise ValueError('GROUP_OWNER_GUARD_SEAM_NOT_FOUND')
    body = body.replace(old,new,1)
    raw[name] = body
    name = 'experiments/manual_dec01_memory/cohort.py'
    body = (R/name).read_bytes()
    body = body.replace(b'runs/manual_dec02_matched/', b'runs/manual_dec03c_batch/')
    body = body.replace(b'PHASE_MATCHED_FOUR_DEC02_20261201', b'PHASE_MATCHED_FOUR_REPAIRED_20261202')
    body = body.replace(b"f'dec02_{i:02d}'", b"f'batch02_{i:02d}'")
    body = body.replace(b'2026-12-02T07:', b'2026-12-03T12:').replace(b'2026-12-02T09:', b'2026-12-03T18:')
    body = body.replace(b'runs_global_cap_bytes=44*1024**3', b'runs_global_cap_bytes=76*1024**3')
    raw[name] = body
    name = 'experiments/manual_dec01_memory/night.py'
    body = (R/name).read_bytes()
    body = body.replace(b"'manual_dec02_matched_'", b"'manual_dec03c_batch_'")
    body = body.replace(b'phase-dec02-matched.service', UNIT.encode())
    body = body.replace(b"f'dec02_{i:02d}'", b"f'batch02_{i:02d}'")
    body = body.replace(b'2026-12-02T07:', b'2026-12-03T12:').replace(b'2026-12-02T09:', b'2026-12-03T18:')
    body = changes.replace(body,
        b"    assert sha(REGISTRY)==read(R/'runs/manual_dec01_memory_comparison/PROBE_SOURCE.json')['files'][str(REGISTRY.relative_to(R))]",
        b"    assert read(REGISTRY)['tag']=='PHASE_MATCHED_FOUR_REPAIRED_20261202'")
    body = changes.replace(body, b"    return {str(p.relative_to(R)) for p in names}",
        b"    from experiments.manual_dec03c_batch_repair.namespace import HERE,MANIFEST\n"
        b"    names.extend([MANIFEST,MANIFEST.parent/'SAVED_INPUT_REGRESSION.json',HERE/'PROTOCOL.md',*HERE.glob('*.py')])\n"
        b"    names.extend(R/v['physical'] for v in read(MANIFEST)['overlay'].values())\n"
        b"    return {str(p.relative_to(R)) for p in names}")
    raw[name] = body
    rows = {}
    directory = OUT/'source_view'
    directory.mkdir()
    for name, body in raw.items():
        compile(body, str(R/name), 'exec', dont_inherit=True)
        physical = directory/(str(len(rows))+'_'+Path(name).name)
        save(physical, body)
        rows[name] = dict(physical=str(physical.relative_to(R)), sha256=sha256(body).hexdigest(),
                          original_sha256=sha256((R/name).read_bytes()).hexdigest())
    save(MANIFEST, encoded(dict(overlay=rows, methods=['PSF','PCBF','SCCR','PRIEST'],
        original_sources_preserved=True, old_once_reopened=False,
        cutoff='2026-12-03T12:00:00+08:00', close='2026-12-03T18:00:00+08:00',
        calendar_assumption='Fresh finite batch requested December 2, bounded through the next morning.',
        authority='不是有效比较还跑什么？思考怎么继续，抓紧时间；一个算法12项一起跑，多个算法用多个cpu；不要抢cpu资源。继续。')))


def command(arguments):
    manifest = json.loads(MANIFEST.read_bytes())
    cmd = ['bwrap', '--bind', '/', '/', '--dev', '/dev']
    for name, row in manifest['overlay'].items():
        physical = R/row['physical']
        assert sha256((R/name).read_bytes()).hexdigest() == row['original_sha256']
        assert sha256(physical.read_bytes()).hexdigest() == row['sha256']
        cmd.extend(['--ro-bind', str(physical), str(R/name)])
    return [*cmd, '--setenv', 'PHASE_DEC02_REPAIR_VIEW', '1', '--chdir', str(R),
            '--', sys.executable, '-B', *arguments]


def launch():
    assert os.sched_getaffinity(0) == {5}
    prepare()
    results = {}
    for mode in ('baseline', 'fixed'):
        checked = subprocess.run(['taskset', '-c', '0', 'nice', '-n', '19',
            sys.executable, '-B', '-m', 'experiments.manual_dec03c_batch_repair.regression', mode],
            cwd=R, capture_output=True, check=True, timeout=30)
        results[mode] = json.loads(checked.stdout)
    save(OUT/'SAVED_INPUT_REGRESSION.json', encoded(results))
    args = ['systemd-run', '--user', '--no-block', '--collect', '--unit='+UNIT,
            '--property=Type=exec', '--property=KillMode=mixed', '--property=TimeoutStopSec=30s',
            '--property=CPUAffinity=5', '--property=Nice=19', '--property=MemoryMax=8G',
            '--property=MemorySwapMax=0', '--property=RuntimeMaxSec=86400',
            '--property=WorkingDirectory='+str(R),
            '--property=StandardOutput=append:'+str(OUT/'SERVICE_CONSOLE.bin'),
            '--property=StandardError=inherit']
    environment = dict(PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
        MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1', CUDA_VISIBLE_DEVICES='', MUJOCO_GL='osmesa',
        JAX_ENABLE_X64='1', JAX_PLATFORMS='cpu', JAX_ENABLE_COMPILATION_CACHE='false')
    args.extend('--setenv='+k+'='+v for k,v in environment.items())
    subprocess.run([*args, '/usr/bin/aa-exec', '-p', 'chatgpt', '--',
                    *command(['-m', 'experiments.manual_dec03c_batch_repair.supervisor', 'run'])],
                   check=True, timeout=20)


if __name__ == '__main__':
    if sys.argv[1:] == ['launch']:
        launch()
    else:
        raise ValueError('Select launch')
