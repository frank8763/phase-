"""Execute one unused stage for the selected frozen lane and keep its original once semantics."""
import os
from pathlib import Path
import sys
from experiments.manual_dec01_memory import night,overnight as queue
from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.publish_initializer_inputs import enc,save

R=night.R


def main(op,method,args):
    from experiments.manual_dec01_remaining import afternoon_ready,afternoon_stop,departure_gate
    from experiments.manual_dec01_remaining.departure_archive_recovery import ready
    from experiments.manual_dec01_remaining.departure_source_publish import publish as prior_publish
    root=R/'runs'/night.ROOTS[method]
    env=queue.pin(method)
    night.check_service()
    night.verify_versions()
    original=transport.api
    def retry(route,*,value=None):
        return original(route,value=value) if value is not None else transport.readonly(lambda:original(route),[])
    transport.api=retry
    if op=='qualify':
        receipt=root/'ACTUAL_INPUT_RECOVERY.json'
        if not receipt.exists():
            if method in ('PSF','PCBF'):
                from experiments.manual_dec02_filters.production_source import publish
                publish(method)
            else:
                prior_publish(ROOT=root,TAG='phase-dec02-matched-'+method.lower()+'-source')
        if method!='PRIEST':
            return int(not queue.qualify(method))
        # Previous independent launcher finished the fixed stop. Verify the
        # actual closed result and continue only the unused stages.
        assert afternoon_stop.stopped(root)['passed']
        if not (root/'RESULT_REMOTE_CLOSURE.json').is_file():afternoon_stop.archive(root)
        for stage,module in [('ONLINE','afternoon_peer'),('CAPACITY','afternoon_capacity')]:
            code=queue.invoke(root/(stage+'_CONSOLE.bin'),queue.PKG+module,['owner',str(root),method],env)
            if code:raise ValueError(stage+' qualification returned '+str(code))
        try:afternoon_ready.complete(root,method)
        except RuntimeError:
            if not (root.with_name(root.name+'_ready_sync')/'RELEASE_RESPONSE.json').is_file():raise
            ready(root,method)
        exposed='common_07'
        code=queue.invoke(root/'DEPARTURE_CONSOLE.bin','experiments.manual_four_lane.group_owner',
                          ['--batch-priest',exposed,'--priest-departure-qualification'],env)
        owner=root/'departure_qualification/PRIEST'/exposed
        if (owner/'COMPLETION.json').is_file():departure_gate.archive(root)
        if code:raise ValueError('PRIEST movement qualification returned '+str(code))
        departure_gate.verify_admission(root,night.sha(root/'FROZEN_SOURCE_INPUTS.json.gz'))
        save(root/'NIGHT_QUALIFICATION.json',enc(dict(passed=True,snapshot_sha256=night.sha(root/'FROZEN_SOURCE_INPUTS.json.gz'))))
    elif op=='run':
        assignments=dict(zip(args[::2],args[1::2],strict=True))
        for m in assignments:
            r=R/'runs'/night.ROOTS[m]
            assert night.read(r/'NIGHT_QUALIFICATION.json')['passed'] and night.read(r/'READY_REMOTE_CLOSURE.json')['all_actual_Git_block_member_whole_index_SHA']
        queue.experiment(assignments)
        for m,tid in assignments.items():
            if not (R/'runs'/night.ROOTS[m]/'assignments'/m/tid/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json').is_file():
                raise ValueError('Formal assignment did not archive: '+m+' '+tid)
    else:raise ValueError(op)
    return 0


if __name__=='__main__':raise SystemExit(main(sys.argv[1],sys.argv[2],sys.argv[3:]))
