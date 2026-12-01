"""Build and verify the filter-only frozen observer correction in a private mount."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from experiments.manual_dec01_memory import night
from experiments.manual_four_lane.publish_initializer_inputs import enc,save

R=night.R
HERE=Path(__file__).resolve().parent
OUT=R/'runs/manual_dec02_filter_observer'
TARGET='experiments/manual_four_lane/online_peer_qualification.py'
NIGHT='experiments/manual_dec01_memory/night.py'
MANIFEST=OUT/'OBSERVER_INPUTS.json'
METHODS=('PSF','PCBF')


def prepare():
    OUT.mkdir()
    source=(R/TARGET).read_bytes()
    bad=b"                if batch:\n                    record['snapshot_sha256']=recovery['snapshot_sha256']"
    fixed=b"                if c.CAPTURE_LAYOUT == 'PHREC1_BATCH':\n                    record['snapshot_sha256']=recovery['snapshot_sha256']"
    assert source.count(bad)==1
    observer=source.replace(bad,fixed)
    compile(observer,str(R/TARGET),'exec',dont_inherit=True)
    baseline=(R/NIGHT).read_bytes()
    changes=[
        (b"VERSIONS = REGISTRY.parent/'METHOD_VERSIONS.json'",b"VERSIONS = REGISTRY.parent/'FILTER_OBSERVER_METHOD_VERSIONS.json'"),
        (b"ROOTS = {method:'manual_dec02_matched_'+method.lower() for method in LANES}",b"ROOTS = {method:'manual_dec02_matched_'+method.lower()+('_observer' if method in ('PSF','PCBF') else '') for method in LANES}"),
        (b"UNIT = 'phase-dec02-matched.service'",b"UNIT = 'phase-dec02-filter-observer.service'"),
        (b"    return {str(p.relative_to(R)) for p in names}",b"    from experiments.manual_dec02_filters.observer_view import MANIFEST,HERE\n    names.extend([MANIFEST,*HERE.glob('*.py')])\n    return {str(p.relative_to(R)) for p in names}"),
    ]
    namespace=baseline
    for old,new in changes:
        assert namespace.count(old)==1
        namespace=namespace.replace(old,new)
    compile(namespace,str(R/NIGHT),'exec',dont_inherit=True)
    pairs={}
    for name,raw in ((TARGET,observer),(NIGHT,namespace)):
        path=OUT/Path(name).name
        save(path,raw)
        pairs[name]=dict(physical=str(path.relative_to(R)),bytes_sha256=sha256(raw).hexdigest(),
                         prior_sha256=night.sha(R/name))
    oldpsf=R/'runs'/night.ROOTS['PSF']/'online_qualification/PSF'
    oldpcbf=R/'runs'/night.ROOTS['PCBF']/'online_qualification/PCBF'
    assert not (oldpcbf/'ONCE.json').exists() and not night.read(oldpsf/'COMPLETION.json')['passed']
    save(MANIFEST,enc(dict(methods=list(METHODS),scope='Prospectively corrected source for two filter qualifications',
          fix='Correct the batch observer local scope; no change to solver outputs, physics or thresholds.',
          overlay=pairs,old_psf_failure_sha256=night.sha(oldpsf/'COMPLETION.json'),previous_pcbf_online_unused=True,
          filter_full_qualification_per_new_source=1,registry_sha256=night.sha(night.REGISTRY),
          numerical_code_unchanged=True,old_dates_preserved=True,cutoff=night.CUTOFF,close=night.CLOSE)))


def command(args):
    manifest=night.read(MANIFEST)
    cmd=['bwrap','--bind','/','/']
    for virtual,row in manifest['overlay'].items():
        path=R/row['physical']
        assert night.sha(R/virtual)==row['prior_sha256'] and night.sha(path)==row['bytes_sha256']
        cmd.extend(['--ro-bind',str(path),str(R/virtual)])
    return [*cmd,'--chdir',str(R),'--',sys.executable,'-B',*args]


if __name__=='__main__':
    if sys.argv[1:]==['prepare']:prepare()
    else:os.execvp('bwrap',command(sys.argv[1:]))
