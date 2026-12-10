"""Register the fixed Q01 delta and verify inherited sources without model execution."""
import os
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from experiments.v2914_q01_entry import contract as c
from experiments.v2907_sccr_direct_pair.sequence import save

def build():
    c.need(os.sched_getaffinity(0) == {4}, 'Phase CPU4')
    original = c.PAIR/'SOURCE_READBACK.json'
    c.need(c.sha(original) == c.ORIGINAL, 'V2907 original source receipt')
    old = c.read(original)['files']
    for name, digest in old.items():
        c.need(c.sha(ROOT/name) == digest, name)
    hold = c.PAIR/'QUALIFICATION_TECHNICAL_HOLD_20261210.json'
    h = c.read(hold)
    c.need(h['claimed_qualification_arms'] == 2 and not h['qualification_passed'] and
           [a['classification'] for a in h['arms']] == ['strict_arrival','technical_censor'], 'old status')
    window = c.PAIR/'D101_static_QUALIFICATION_WINDOW.json'
    c.need(c.read(window)['cutoff_utc'] == c.CUTOFF.isoformat(), 'block deadline')
    archive = c.PREP/'ANCHOR_ARCHIVE_INDEX.json'
    closure = c.read(c.ANCHOR.parents[1]/'ESCROW/REMOTE_CLOSURE.json')
    c.need(c.sha(archive) == closure['index_sha256'], 'sealed anchor index')
    selected = [c.ANCHOR / n for n in ('INITIAL_STATE.npz','NATIVE_TRACE.npz','SENSORS.json.gz','CONTACTS.json.gz')]
    selected += [c.ANCHOR.parent / n for n in ('SHARED_SENSORS.zip','MECHANISM.json','PAIR_AUDIT.json')]
    members = {m['name']:m for m in c.read(archive)['members']}
    for path in selected:
        key = str(path.relative_to(ROOT))
        c.need(c.sha(path) == members[key]['sha256'], key)
    save(c.PREP/'ARM_TEMPLATE.json', c.settings())
    repair = ROOT/'experiments/v2914_v2907_actor_pipe_repair'
    oldcheck = ROOT/'runs/v2914_v2907_actor_pipe_repair/ISOLATED_READBACK.json'
    c.need(c.read(oldcheck)['source_and_evidence_sha256'][str((repair/'actor_peer.py').relative_to(ROOT))]
           == c.sha(repair/'actor_peer.py'), 'qualified parent adapter')
    own = [*sorted(c.HERE.glob('*.py')), c.HERE/'PROTOCOL.md', repair/'actor_peer.py',
           repair/'RECOVERY_ADDENDUM.md', oldcheck, c.PREP/'ARM_TEMPLATE.json', archive]
    old_receipts = [ROOT/name for a in h['arms'] for name in a['sha256']]
    for a in h['arms']:
        for name,digest in a['sha256'].items():
            c.need(c.sha(ROOT/name)==digest,name)
    captures = [*own, hold, window, original, *old_receipts, *selected]
    dest = c.PREP/'FREEZE.json'
    names = lambda paths: sorted(str(p.relative_to(ROOT)) for p in paths)
    data = dict(attempt_id=c.ATTEMPT, original_source_manifest_sha256=c.ORIGINAL,
                original_source_count=len(old), original_qualification_slots=8, separate_repair_slots=1,
                original_slot_2='technical_censor', scope=str(c.SCOPE.relative_to(ROOT)), archive_tag=c.UNIT,
                original_slot_1_release_id=closure['release_id'], source_version='Q01-entry-1',
                latest_start_utc=c.LATEST.isoformat(), cutoff_utc=c.CUTOFF.isoformat(),
                additional={k:c.sha(ROOT/k) for k in names(captures)},
                published=names([*own,dest]))
    save(dest,data)

if __name__ == '__main__':
    build()
