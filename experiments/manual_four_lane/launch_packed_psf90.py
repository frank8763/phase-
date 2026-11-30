"""Start the single newly authorized PSF PHREC1 fixed-stop qualification."""

import hashlib
import json
import os
from pathlib import Path
import sys

from experiments.manual_four_lane.recording_qualification import change, launch_body
from experiments.manual_four_lane.source_snapshot import load_snapshot


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'runs/manual_psf_packed90_source'
AUTH = SOURCE/'PSF_PACKED90_AUTHORIZATION.json'


def main():
    if os.sched_getaffinity(0)!={5} or len(sys.argv)!=1:
        raise ValueError('EXCLUSIVE_PSF_PACKED90_OWNER_INVOCATION')
    authority = json.loads(AUTH.read_bytes())
    snapshot = load_snapshot(SOURCE/'FROZEN_SOURCE_INPUTS.json.gz')
    if (snapshot['files'][str(AUTH.relative_to(ROOT))]!=hashlib.sha256(AUTH.read_bytes()).hexdigest()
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
    sys.argv[1:] = ['--source-root',str(SOURCE),'--methods','PSF']
    exec(compile(raw,file,'exec',dont_inherit=True),{'__file__':file,'__name__':'__main__',
                                                   'PACKED_LATEST_CLOSE':authority['latest_close_unix']})


if __name__=='__main__':
    main()
