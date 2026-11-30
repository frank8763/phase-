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
DETACHED_SOURCE = ROOT/'runs/manual_psf_packed90_detached_source'
SESSION_SOURCE = ROOT/'runs/manual_psf_packed90_session_source'
QUOTA_SOURCE = ROOT/'runs/manual_psf_packed90_session_quota_source'
CONTACT_SOURCE = ROOT/'runs/manual_psf_packed90_contact_source'
UNIFIED_SOURCE = ROOT/'runs/manual_four_lane_production'
WIRE_SOURCE = ROOT/'runs/manual_four_lane_production_wire'
UNIFIED_LATEST_CLOSE = 1796032800
SESSION_LATEST_CLOSE = 1796027400
FAILED_RESULT_SHA256 = 'c302cb10592adfaded9cd312569c3924fbb32c1f0c0e4a6f61085495b5a8a02e'
INTERRUPTED_SOURCE_SHA256 = '6d992a0563c94899083ba3c70bab21a89b2bb53f8e49640e3068dab964d74caf'


def main():
    args = tuple(sys.argv[1:])
    sources = {(): SOURCE, ('--repaired',): REPAIRED_SOURCE, ('--detached',): DETACHED_SOURCE,
               ('--session',): SESSION_SOURCE, ('--session-quota',): QUOTA_SOURCE,
               ('--session-contact',): CONTACT_SOURCE, ('--unified',): UNIFIED_SOURCE, ('--unified-wire',): WIRE_SOURCE}
    if os.sched_getaffinity(0)!={5} or args not in sources:
        raise ValueError('EXCLUSIVE_PSF_PACKED90_OWNER_INVOCATION')
    source = sources[args]
    auth = source/'PSF_PACKED90_AUTHORIZATION.json'
    authorization_bytes = auth.read_bytes()
    authority = json.loads(authorization_bytes)
    snapshot = load_snapshot(source/'FROZEN_SOURCE_INPUTS.json.gz')
    if source==REPAIRED_SOURCE and (authority.get('prior_failed_result_sha256')!=FAILED_RESULT_SHA256
            or authority.get('scope')!='NEW_USER_AUTHORIZED_REPAIRED_PSF_90_MINUTE_QUALIFICATION'):
        raise ValueError('REPAIRED_PSF_REQUIRES_DISTINCT_AUTHORIZATION')
    if source==DETACHED_SOURCE and (authority.get('prior_interrupted_source_sha256')!=INTERRUPTED_SOURCE_SHA256
            or authority.get('scope')!='NEW_USER_AUTHORIZED_DETACHED_PSF_90_MINUTE_QUALIFICATION'
            or not os.environ.get('INVOCATION_ID')
            or '/phase-psf-phrec1-detached.service' not in Path('/proc/self/cgroup').read_text()):
        raise ValueError('DETACHED_PSF_REQUIRES_DISTINCT_AUTHORIZATION_AND_SERVICE')
    latest_close = 1796018400
    if source in (SESSION_SOURCE, QUOTA_SOURCE, CONTACT_SOURCE, UNIFIED_SOURCE, WIRE_SOURCE):
        scopes = {SESSION_SOURCE: ('NEW_USER_AUTHORIZED_PSF_SESSION_90_MINUTE_QUALIFICATION', 462914576),
                  QUOTA_SOURCE: ('NEW_USER_AUTHORIZED_PSF_SESSION_QUOTA_REPAIR_90_MINUTE_QUALIFICATION', 462919819),
                  CONTACT_SOURCE: ('NEW_USER_AUTHORIZED_PSF_CONTACT_REPAIR_90_MINUTE_QUALIFICATION', 462925572),
                  UNIFIED_SOURCE: ('NEW_USER_AUTHORIZED_UNIFIED_PSF_QUALIFICATION', 463003836),
                  WIRE_SOURCE: ('NEW_USER_AUTHORIZED_UNIFIED_PSF_WIRE_QUALIFICATION', authority.get('previous_refusal_release'))}
        if ((authority.get('scope'), authority.get('previous_refusal_release'))!=scopes[source]
                or (source==WIRE_SOURCE and not isinstance(authority.get('previous_refusal_release'),int))
                or os.getsid(0)!=os.getpid()):
            raise ValueError('PSF_REQUIRES_NEW_AUTHORITY_AND_OWN_SESSION')
        from experiments.manual_four_lane.owner_budget import PREPARATION_CAP, require_reservation
        reservation = source/'GROUP_RESERVATION.json'
        reservation_bytes = reservation.read_bytes()
        if (snapshot['files'][str(reservation.relative_to(ROOT))]!=hashlib.sha256(reservation_bytes).hexdigest()
                or authority.get('group_reservation_sha256')!=hashlib.sha256(reservation_bytes).hexdigest()
                or authority.get('preparation_cap_bytes')!=PREPARATION_CAP):
            raise ValueError('PSF_REQUIRES_MATCHED_FROZEN_RESERVATION_BEFORE_ONCE')
        require_reservation(json.loads(reservation_bytes))
        latest_close = UNIFIED_LATEST_CLOSE if source in (UNIFIED_SOURCE,WIRE_SOURCE) else SESSION_LATEST_CLOSE
    if (snapshot['files'][str(auth.relative_to(ROOT))]!=hashlib.sha256(authorization_bytes).hexdigest()
            or authority['qualification_role']!='FIXED2200_PACKED_CAPTURE_REPLAY_PREFIX_AUDIT'
            or authority['methods']!=['PSF'] or authority['qualification_seconds']!=5400
            or authority['normal_seconds']!=4200 or authority['same_scope_attempts']!=1
            or authority['original_vehicle_algorithms_authorized_in_qualification'] is not False
            or authority['latest_close_unix']!=latest_close):
        raise ValueError('FROZEN_NEW_PSF_PACKED90_AUTHORIZATION_REQUIRED')
    raw = launch_body()
    raw = change(raw,b'if now+5410>1796011200:',b'if now+5410>PACKED_LATEST_CLOSE:')
    raw = change(raw,b'if time.time()+5410>1796011200:',b'if time.time()+5410>PACKED_LATEST_CLOSE:')
    raw = change(raw,b'NO_INITIALIZER_ADMISSION_AT_OR_AFTER_MONDAY12',b'NEW_PSF_90_MINUTE_QUALIFICATION_WINDOW_NO_LONGER_FITS')
    if source in (SESSION_SOURCE, QUOTA_SOURCE, CONTACT_SOURCE, UNIFIED_SOURCE,WIRE_SOURCE):
        raw = change(raw,b"   group.attach(method,process)\n   logs[method]=(own/'OWNER_CONSOLE.bin').open('xb')\n   sel.register(process.stdout,selectors.EVENT_READ,method)",
                     b"   logs[method]=(own/'OWNER_CONSOLE.bin').open('xb')\n   sel.register(process.stdout,selectors.EVENT_READ,method)\n   try:\n    group.attach(method,process)\n   except BaseException:\n    stop(process)\n    drain()\n    raise")
    file = str(Path(__file__).with_name('launch_initializer_qualification.py'))
    sys.argv[1:] = ['--source-root',str(source),'--methods','PSF']
    exec(compile(raw,file,'exec',dont_inherit=True),{'__file__':file,'__name__':'__main__',
                                                   'PACKED_LATEST_CLOSE':authority['latest_close_unix']})


if __name__=='__main__':
    main()
