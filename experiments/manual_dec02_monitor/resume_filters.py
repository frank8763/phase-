"""Resume the unused gates of the observer source from its completed fixed stop."""
import os
import time
from pathlib import Path

from experiments.manual_dec01_memory import night, overnight
from experiments.manual_dec01_remaining import afternoon_capacity, afternoon_ready, afternoon_stop
from experiments.manual_dec01_remaining.departure_archive_recovery import ready as recover_ready
from experiments.manual_dec01_remaining.recover_publication import publish_fresh, run as recover_stop
from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.v2334_four_lane_io.entry_support import Group

ROOT=night.REGISTRY.parent


def pending(root, method):
    path=root/'NIGHT_QUALIFICATION.json'
    if not path.is_file():
        return False
    value=night.read(path)
    return (value.get('stage')=='fixed' and value.get('passed') is False
            and str(value.get('error')).endswith("('NEW_RELEASE_ABSENCE_REQUIRED')")
            and not (root/'RESULT_REMOTE_CLOSURE.json').exists()
            and not (root/'online_qualification'/method/'ONCE.json').exists()
            and not root.with_name(root.name+'_stop_sync').exists())


def complete(method):
    root=night.R/'runs'/night.ROOTS[method]
    assert root.name.endswith('_observer') and pending(root,method)
    assert os.sched_getaffinity(0)=={5} and time.time()<night.CUTOFF
    night.check_service()
    night.verify_versions()
    Group().close()
    result=afternoon_stop.stopped(root)
    original=root/'ROUND_RESULT.json'
    assert result['passed'] and all(night.read(original)[k]==v for k,v in result.items())
    old=root/'NIGHT_QUALIFICATION.json'
    preserved=root/'NIGHT_QUALIFICATION_TRANSPORT_FAILURE.json'
    save(preserved,old.read_bytes())
    scope=root.with_name(root.name+'_observer_fixed_stop_sync')
    owner=root/'qualification'/method
    paths=[p for p in owner.rglob('*') if p.is_file() and not p.is_symlink()
           and not {'cache','tmp','analytical_cache','__pycache__'}.intersection(p.relative_to(owner).parts)]
    paths.extend([original,preserved,root/'ACTUAL_INPUT_RECOVERY.json',Path(__file__).resolve(),
                  root/'INITIALIZER_GROUP_ONCE.json',root/'QUALIFICATION_LAUNCHER_CONSOLE.bin'])
    members=sorted({str(p.relative_to(night.R)) for p in paths})
    code=[str(p.relative_to(night.R)) for p in (original,preserved,Path(__file__).resolve(),owner/'COMPLETION.json')]
    try:
        closure=publish_fresh(root=scope,tag=f'phase-dec02-matched-{method.lower()}-observer-fixed-stop',
              code=code,members=members,summary=dict(result,
                commit_message=f'Archive the corrected {method} observer fixed-stop result',
                release_name=f'{method} corrected observer qualification',
                release_body='Complete vehicle capture, replay and independent audit from the observer snapshot.'))
    except RuntimeError:
        if not (scope/'RELEASE_RESPONSE.json').is_file():
            raise
        closure=recover_stop(scope)
    assert closure['all_actual_Git_block_member_whole_index_SHA'] and closure['snapshot_sha256']==result['snapshot_sha256']
    save(root/'RESULT_REMOTE_CLOSURE.json',enc(closure))
    env=overnight.pin(method)
    assert not (root/'ONLINE_CONSOLE.bin').exists()
    code=overnight.invoke(root/'ONLINE_CONSOLE.bin','experiments.manual_four_lane_batch.online_round',[],env)
    assert code==0 and night.read(root/'online_qualification'/method/'COMPLETION.json')['passed']
    code=overnight.invoke(root/'CAPACITY_CONSOLE.bin','experiments.manual_dec01_remaining.afternoon_capacity',
                          ['owner',str(root),method],env)
    assert code==0 and night.read(root/'capacity_qualification'/method/'COMPLETION.json')['passed']
    try:
        afternoon_ready.complete(root,method)
    except RuntimeError:
        if not (root.with_name(root.name+'_ready_sync')/'RELEASE_RESPONSE.json').is_file():
            raise
        recover_ready(root,method)
    final=root/'NIGHT_QUALIFICATION_OBSERVER_RESUMED.json'
    save(final,enc(dict(passed=True,snapshot_sha256=result['snapshot_sha256'],
                        saved_fixed_stop_result_sha256=result['actual_result_sha256'],
                        original_transport_failure_sha256=night.sha(preserved))))
    tmp=root/'NIGHT_QUALIFICATION_NEXT.json'
    save(tmp,final.read_bytes())
    tmp.replace(old)
    return 0
