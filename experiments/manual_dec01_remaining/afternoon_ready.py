"""Build the real source-bound formal gate receipts from the three closed qualifications."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time

from experiments.manual_dec01_remaining.afternoon_peer import read, sha, sources
from experiments.manual_dec01_remaining.afternoon_stop import stopped
from experiments.manual_four_lane.publish_initializer_inputs import enc,save
from experiments.manual_four_lane_batch.production_capacity import RemainingProductionBudget, remaining_bound
from experiments.manual_dec01_remaining.recover_publication import publish_fresh


R=Path(__file__).resolve().parents[2]


def complete(root, method):
    if os.sched_getaffinity(0)!={5}:
        raise ValueError('AFTERNOON_READY_CPU5')
    core,files=sources(root,method)
    sf=root/'SOURCE_FREEZE.json'
    source_receipt=read(root/'ACTUAL_INPUT_RECOVERY.json')
    proof=stopped(root)
    assert proof['passed'] and proof['snapshot_sha256']==core['snapshot_sha256']
    fixed=root/'qualification'/method/'actual/RESULT.json'
    peer_owner=root/'online_qualification'/method
    capacity_owner=root/'capacity_qualification'/method
    peer=peer_owner/'actual/RESULT.json'
    load=capacity_owner/'actual/RESULT.json'
    for p in (peer,load):
        result=read(p); closure=read(p.parents[1]/'COMPLETION.json')
        if (result['snapshot_sha256']!=core['snapshot_sha256'] or result['passed'] is not True
                or closure['passed'] is not True or closure['result_sha256']!=sha(p)):
            raise ValueError('AFTERNOON_GATE_NOT_ACTUAL_AND_SAME_SOURCE')
    load_report=read(load)
    recording=read(fixed)
    reserve=remaining_bound(method)
    if (not load_report['work_and_file_reconciled'] or load_report['queries']!=11520
            or load_report['original_frame_count']!=23053 or load_report['record_reservation']!=reserve
            or recording['prediction_evidence_closed'] is not True or not recording['batch_records']['progress']['independent_history_and_latest_verified']):
        raise ValueError('AFTERNOON_CAPACITY_RECORDERS_STILL_INCOMPLETE')
    actual=int(subprocess.check_output(['du','-sx','-B1',str(R/'runs')],text=True,timeout=30).split()[0])
    budget=RemainingProductionBudget(actual,method).report()
    folder=root/'methods'/method
    folder.mkdir(parents=True,exist_ok=False)
    certificate=folder/'CAPACITY_CERTIFICATE.json'
    save(certificate,enc(dict(scope='ACTUAL_SOURCE_COMPLETE_WRITER_CAPACITY',method=method,passed=True,
            current_allocated_census_bytes=actual,one_lane_peak=budget['joint_peak'],
            full_reserved_writer_limits=reserve,recorded_prediction_load_queries=load_report['queries'],
            measured_prediction_bytes=load_report['prediction_bytes'],
            actual_source_sha256=core['scientific_source_sha256'],
            actual_fixed_stop_native=proof['actual_native'],original_replay=proof['replay'],
            independent_audit=proof['independent_audit_passed'],
            geometry_origin_scope='one actual saved t0 case for volume stress',
            evidence_sha256={str(p.relative_to(R)):sha(p) for p in (fixed,peer,load)})))
    gates={name:fixed for name in ('complete_capture_lifecycle','model_initializer','original_replay','independent_auditor')}
    gates.update(full_runtime_source_closure=peer,worst_case_capacity=certificate)
    evidence={str(p.relative_to(R)):sha(p) for p in gates.values()}
    source_sha=core['scientific_source_sha256']
    core_sha=sha(sf)
    qualification=folder/'SOURCE_QUALIFICATION.json'
    save(qualification,enc(dict(scope='MANUAL_FOUR_LANE_ACTUAL_SCIENTIFIC_PREREQUISITES',passed=True,
        method=method,synthetic_only=False,core_sha256=core_sha,scientific_source_sha256=source_sha,
        capture_layout=core['capture_layout'],
        gates={k:dict(method=method,gate_kind=k,actual_source_sha256=source_sha,passed=True,
                      synthetic_only=False,evidence_path=str(p.relative_to(R)),evidence_sha256=sha(p))
               for k,p in gates.items()},
        remote_source_recovery=dict(method=method,core_sha256=core_sha,commit=source_receipt['commit'],
            release_id=source_receipt['release_id'],all_actual_remote_block_member_whole_index_SHA=True,
            actual_remote_git_blob_bytes=source_receipt['actual_remote_Git_blobs']))))
    selected=[p for owner in (peer_owner,capacity_owner) for p in owner.rglob('*') if p.is_file()]
    tag_method=method.lower()
    if root.name=='manual_dec01_priest_departure_production':
        tag_method='priest-departure'
    if root.name=='manual_dec01_priest_departure_profile_production':
        tag_method='priest-departure-profile'
    if root.name=='manual_dec01_priest_departure_straight_production':
        tag_method='priest-departure-straight'
    if root.name=='manual_dec01_priest_steering_transition_production':
        tag_method='priest-steering-transition'
    from experiments.manual_dec01_remaining.priest_online import LOW_SPEED_AUTHORIZATIONS
    if LOW_SPEED_AUTHORIZATIONS.intersection(files):
        regression=root/'low_speed_regression/RESULT.json'
        receipt=root/'low_speed_regression/REMOTE_CLOSURE.json'
        verified=read(receipt)
        result=read(regression)
        if (result['passed'] is not True or result['snapshot_sha256']!=core['snapshot_sha256']
                or verified['snapshot_sha256']!=core['snapshot_sha256']
                or verified.get('result_sha256')!=sha(regression)
                or not verified['all_actual_Git_block_member_whole_index_SHA']):
            raise ValueError('PRIEST_REQUIRES_VERIFIED_ACTUAL_SECOND_FRAME_REGRESSION')
        tag_method='priest-low-speed'
        selected.extend((regression,receipt))
    from experiments.manual_four_lane.priest_projection import SIGNED_ORIGIN_AUTHORIZATION
    if SIGNED_ORIGIN_AUTHORIZATION in files:
        retained=root/'retained_online/PRIEST'
        retained_result=retained/'actual/RESULT.json'
        report=read(retained_result)
        completion=read(retained/'COMPLETION.json')
        if (completion['result_sha256']!=sha(retained_result) or completion['passed'] is not True
                or report['snapshot_sha256']!=core['snapshot_sha256'] or report['retained_origin_native']!=15
                or report['independent_projection_readback'] is not True
                or report['worker_close']['NLP_returns']!=1):
            raise ValueError('PRIEST_REQUIRES_ACTUAL_SIGNED_ORIGIN_AND_CLOSE_COUNTER')
        tag_method='priest-signed-origin'
        selected.extend(p for p in retained.rglob('*') if p.is_file())
    code=[Path(__file__).resolve(),Path(__file__).with_name('afternoon_peer.py'),Path(__file__).with_name('afternoon_capacity.py'),
          Path(__file__).with_name('recover_publication.py'),
          certificate,qualification,peer,load]
    members=sorted({str(p.relative_to(R)) for p in set(code+selected+[fixed,root/'RESULT_REMOTE_CLOSURE.json'])})
    from experiments.manual_dec01_memory import night
    tag=(f'phase-dec02-matched-{method.lower()}-ready' if root.name in night.BY_ROOT
         else f'phase-dec01-afternoon-{tag_method}-ready-20261201')
    if tag_method=='priest-steering-transition':
        from experiments.manual_dec01_remaining.departure_ready_resume import publish_prepared
        receipt=publish_prepared(root,tag=tag,code=[p for p in code if p.is_relative_to(root)],
            members=[R/name for name in members],
            summary=dict(snapshot_sha256=core['snapshot_sha256'],actual_capacity_queries=load_report['queries'],formal_starts=0))
        return dict(method=method,qualification_release=receipt['release_id'],task=read(root/'AUTHORIZATION.json')['formal_assignments'][method],
                    before_formal_cutoff=time.time()<read(root/'AUTHORIZATION.json')['new_vehicle_cutoff_unix'])
    name=str(qualification.relative_to(R))
    receipt=publish_fresh(root=root.with_name(root.name+'_ready_sync'),
       tag=tag,
       code=[str(p.relative_to(R)) for p in code],members=members,standalone=[name],
       summary=dict(commit_message=f'Verify the same-source {method} formal prerequisites',
          release_name=f'Afternoon {method} admission evidence',
          release_body='Actual same-source fixed-stop, controller and full prediction-record load. No formal outcome in this archive.',
          snapshot_sha256=core['snapshot_sha256']))
    remote=receipt['standalone'][name]
    save(folder/'REMOTE_READY_RECEIPT.json',enc(dict(method=method,capture_layout=core['capture_layout'],
        qualification_sha256=sha(qualification),actual_remote_asset_bytes_sha256=remote['sha256'],
        actual_remote_asset_size=remote['bytes'],asset_id=remote['asset_id'],actual_read_unix=remote['read_unix'],
        source_release_id=source_receipt['release_id'],release_id=receipt['release_id'],core_sha256=core_sha,
        actual_qualification_archive_verified=True,evidence_sha256=evidence)))
    save(root/'READY_REMOTE_CLOSURE.json',enc(receipt))
    return dict(method=method,qualification_release=receipt['release_id'],task=read(root/'AUTHORIZATION.json')['formal_assignments'][method],
                before_formal_cutoff=time.time()<read(root/'AUTHORIZATION.json')['new_vehicle_cutoff_unix'])


if __name__=='__main__':
    print(json.dumps(complete(Path(sys.argv[1]).absolute(),sys.argv[2]),sort_keys=True))
