"""Complete the three explicitly authorized unused PRIEST stages."""
import os

from experiments.manual_dec02_resume.queue import OUT, PRIEST_ROOT, batch, encoded, invoke, night, save
from experiments.manual_dec02_stop_archive.close import save_same
from experiments.manual_dec02_resume.transport import install


def run():
    from experiments.manual_dec01_memory import overnight
    from experiments.manual_dec01_remaining import afternoon_stop, afternoon_ready, departure_gate
    from experiments.manual_dec01_remaining.recover_publication import publish_fresh
    root = PRIEST_ROOT
    night.check_service()
    night.verify_versions()
    install()
    assert batch.read(OUT/'AUTHORIZATION.json')['priest_unused_stages_explicitly_authorized']
    fixed = afternoon_stop.stopped(root)
    assert fixed['passed'] and fixed['actual_native']==2200
    old = root.with_name(root.name+'_qualification_failure_sync')/'REMOTE_CLOSURE.json'
    archived = batch.read(old)
    assert archived['all_actual_Git_block_member_whole_index_SHA']
    assert archived['snapshot_sha256']==fixed['snapshot_sha256']
    save_same(root/'RESULT_REMOTE_CLOSURE.json', old.read_bytes())
    os.environ.update(PHASE_BATCH_SOURCE='matched-priest',PHASE_UNIFIED_PSF_ROOT='batch-matched-priest')
    env = dict(os.environ)
    stages = [
        ('online','experiments.manual_dec01_remaining.afternoon_peer',['owner',str(root),'PRIEST'],'online_qualification'),
        ('capacity','experiments.manual_dec01_remaining.afternoon_capacity',['owner',str(root),'PRIEST'],'capacity_qualification'),
    ]
    stage = 'online'
    result = dict(passed=False,snapshot_sha256=fixed['snapshot_sha256'],original_failure_preserved=True)
    try:
        for stage,module,args,folder in stages:
            assert not (root/folder/'PRIEST').exists()
            code = overnight.invoke(root/(stage.upper()+'_CONSOLE.bin'),module,args,env)
            assert code==0 and batch.read(root/folder/'PRIEST/COMPLETION.json')['passed'],stage
        stage = 'ready'
        publisher = afternoon_ready.publish_fresh
        def ready_publish(**options):
            options['tag']=options['tag'].replace('dec02-matched-','dec02-batch-')
            return publisher(**options)
        afternoon_ready.publish_fresh = ready_publish
        afternoon_ready.complete(root,'PRIEST')
        stage = 'departure'
        owner = root/'departure_qualification/PRIEST/common_07'
        assert not (owner/'PILOT_ONCE_CLAIM.json').exists()
        code = overnight.invoke(root/'DEPARTURE_CONSOLE.bin','experiments.manual_four_lane.group_owner',
            ['--batch-priest','common_07','--priest-departure-qualification'],env)
        original = departure_gate.publish_fresh
        def departure_publish(**options):
            options['tag']=options['tag'].replace('dec02-matched','dec02-batch')
            return original(**options)
        departure_gate.publish_fresh = departure_publish
        if (owner/'COMPLETION.json').exists():
            departure_gate.archive(root)
        assert code==0,'departure'
        departure_gate.verify_admission(root,fixed['snapshot_sha256'])
        result['passed']=True
    except Exception as error:
        result.update(stage=stage,error=repr(error))
    save(OUT/'PRIEST_RESULT.json',encoded(result))
    paths = [OUT/'PRIEST_RESULT.json',OUT/'AUTHORIZATION.json',root/'NIGHT_QUALIFICATION.json',
             root/'ROUND_RESULT.json',root/'RESULT_REMOTE_CLOSURE.json']
    for folder in ('online_qualification','capacity_qualification'):
        paths.extend(p for p in (root/folder).rglob('*') if p.is_file() and not p.is_symlink()
                     and not {'cache','tmp','analytical_cache','__pycache__'}.intersection(p.parts))
    names = sorted({str(p.relative_to(batch.R)) for p in paths})
    proof = publish_fresh(root=OUT/'priest_continuation_sync',tag='phase-dec02-priest-unused-stage-continuation',
        code=[str((OUT/'PRIEST_RESULT.json').relative_to(batch.R))],members=names,
        summary=dict(snapshot_sha256=fixed['snapshot_sha256'],commit_message='Preserve PRIEST unused-stage continuation result',
            release_name='PRIEST resumed same-source qualification',release_body='Original fixed stop reused after verified closure. One attempt each for unused online, capacity and departure stages.'))
    save(OUT/'PRIEST_REMOTE_CLOSURE.json',encoded(proof))
    return int(not result['passed'])
