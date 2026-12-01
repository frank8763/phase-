"""Publish a corrected filter source without altering the canonical historical files."""
from pathlib import Path
import time
from experiments.manual_dec01_memory import night
from experiments.manual_dec02_filters.observer_view import MANIFEST,HERE
from experiments.manual_dec01_remaining.afternoon_peer import read,sha
from experiments.manual_dec01_remaining.recover_publication import publish_fresh
from experiments.manual_four_lane.publish_initializer_inputs import enc,save
from experiments.manual_four_lane.source_snapshot import load_snapshot


def publish(method):
    from experiments.manual_dec01_remaining.departure_archive_recovery import recover
    root=night.R/'runs'/night.ROOTS[method]
    tag='phase-dec02-matched-'+method.lower()+'-observer-source'
    out=root.with_name(root.name+'_source_sync')
    snapshot=root/'FROZEN_SOURCE_INPUTS.json.gz'
    snap=load_snapshot(snapshot)
    state=night.read(MANIFEST)
    for virtual,row in state['overlay'].items():
        assert sha(night.R/row['physical'])==sha(night.R/virtual)==snap['files'][virtual]==row['bytes_sha256']
    paths=[night.REGISTRY,night.COHORT,night.VERSIONS,*HERE.glob('*.py'),*MANIFEST.parent.glob('*.json'),
           *(night.R/row['physical'] for row in state['overlay'].values()),*(p for p in root.rglob('*') if p.is_file())]
    # The source includes the mounted canonical code as well as distinct physical
    # restoration paths. Only physical variant paths are committed to the main tree.
    selected=sorted({str(p.relative_to(night.R)) for p in paths})
    assert not set(selected).intersection(state['overlay'])
    assert not out.exists() and not (root/'ACTUAL_INPUT_RECOVERY.json').exists()
    try:
        proof=publish_fresh(root=out,tag=tag,code=selected,members=selected,source_snapshot=snapshot,
            summary=dict(snapshot_sha256=sha(snapshot),commit_message='Freeze corrected matched '+method+' result observer',
                release_name=method+' matched source with corrected observer',
                release_body='Full recoverable numerical and recording source. Observer-only amendment, no prior results replaced.'))
    except RuntimeError:
        if not (out/'RELEASE_RESPONSE.json').is_file():raise
        proof=recover(out)
    assert proof['all_actual_Git_block_member_whole_index_SHA'] and proof['snapshot_sha256']==sha(snapshot)
    save(root/'ACTUAL_INPUT_RECOVERY.json',enc(dict(proof,every_actual_remote_block_member_whole_index_SHA=True,
         actual_source_files=len(snap['files']),scientific_source_sha256=snap['scientific_source_sha256'])))
