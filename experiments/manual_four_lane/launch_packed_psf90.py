"""Start an explicitly authorized, single-use PSF PHREC1 qualification."""

import hashlib
import json
import os
from pathlib import Path
import sys

from experiments.manual_four_lane.recording_qualification import change, launch_body
from experiments.manual_four_lane.source_snapshot import load_snapshot


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'runs/manual_psf_packed90_source'
REPAIRED_SOURCE = ROOT/'runs/manual_psf_packed90_repaired_source'
FAILED_RESULT_SHA256 = 'c302cb10592adfaded9cd312569c3924fbb32c1f0c0e4a6f61085495b5a8a02e'


def main():
    if os.sched_getaffinity(0)!={5} or sys.argv[1:] not in ([], ['--repaired']):
        raise ValueError('EXCLUSIVE_PSF_PACKED90_OWNER_INVOCATION')
    source = REPAIRED_SOURCE if sys.argv[1:] else SOURCE
    auth = source/'PSF_PACKED90_AUTHORIZATION.json'
    authorization_bytes = auth.read_bytes()
    authority = json.loads(authorization_bytes)
    snapshot = load_snapshot(source/'FROZEN_SOURCE_INPUTS.json.gz')
    if source==REPAIRED_SOURCE and (authority.get('prior_failed_result_sha256')!=FAILED_RESULT_SHA256
            or authority.get('scope')!='NEW_USER_AUTHORIZED_REPAIRED_PSF_90_MINUTE_QUALIFICATION'):
        raise ValueError('REPAIRED_PSF_REQUIRES_DISTINCT_AUTHORIZATION')
    if (snapshot['files'][str(auth.relative_to(ROOT))]!=hashlib.sha256(authorization_bytes).hexdigest()
            or authority['qualification_role']!='FIXED2200_PACKED_CAPTURE_REPLAY_PREFIX_AUDIT'
            or authority['methods']!=['PSF'] or authority['qualification_seconds']!=5400
            or authority['normal_seconds']!=4200 or authority['same_scope_attempts']!=1
            or authority['original_vehicle_algorithms_authorized_in_qualification'] is not False
            or authority['latest_close_unix']!=1796018400):
        raise ValueError('FROZEN_NEW_PSF_PACKED90_AUTHORIZATION_REQUIRED')
    raw = launch_body()
    raw = change(raw,b'if now+5410>1796011200:',b'if now+5410>PACKED_LATEST_CLOSE:')
    raw = change(raw,b'if time.time()+5410>1796011200:',b'if time.time()+5410>PACKED_LATEST_CLOSE:')
    raw = change(raw,b'NO_INITIALIZER_ADMISSION_AT_OR_AFTER_MONDAY12',b'NEW_PSF_90_MINUTE_QUALIFICATION_WINDOW_NO_LONGER_FITS')
    file = str(Path(__file__).with_name('launch_initializer_qualification.py'))
    sys.argv[1:] = ['--source-root',str(source),'--methods','PSF']
    exec(compile(raw,file,'exec',dont_inherit=True),{'__file__':file,'__name__':'__main__',
                                                   'PACKED_LATEST_CLOSE':authority['latest_close_unix']})


if __name__=='__main__':
    main()
