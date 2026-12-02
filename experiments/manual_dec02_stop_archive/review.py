"""Create the final stopped-batch ledger from frozen, already recorded results."""
from collections import Counter
from pathlib import Path
import os
import subprocess

from experiments.manual_dec02_batch_observer.monitor import observed, write
from experiments.manual_dec02_monitor.verify_formal import verify
from experiments.manual_dec02_monitor.checkpoint import owned
from experiments.manual_dec02_stop_archive.close import BATCH, R, enable_transport, read, save_same
from experiments.manual_dec02_stop_archive.disk import OUT
from experiments.manual_dec01_remaining.recover_publication import publish_fresh
from experiments.manual_four_lane.publish_initializer_inputs import enc
from experiments.v2334_four_lane_io.entry_support import Group

DOC=R/'docs/PHASE_STOP_REVIEW_20261202.md'
PRIEST=R/'runs/manual_dec02_batch_priest_qualification_failure_sync/REMOTE_CLOSURE.json'
PREVIOUS=R/'runs/manual_dec02_matched'
FORMAL='AFTERNOON_FORMAL_REMOTE_CLOSURE.json'
STATE='DEC02_EXPERIMENTS_STOPPED_BY_USER'


def ledger():
    Group().close()
    observation=observed()
    assert observation['batch_completion_present'] and observation['service_state']=='inactive'
    assert observation['observed_formal']['counts']=={'VALID_REFUSAL':4,'UNEXECUTED':44}
    owners=sorted((R/'runs').glob('manual_dec02_batch_*/assignments/*/*/'+FORMAL))
    assert len(owners)==4
    rows=[]
    for path in owners:
        row=verify(path.parent)
        assert row==read(path.parent/'POST_ARCHIVE_VERIFICATION.json') and row['raw_record']['independent_audit']
        rows.append(row)
    identities=[owned(path) for path in BATCH.glob('*.child.json')]
    assert identities and all(not v['live'] for v in identities)
    for kind in ('list-units','list-timers'):
        units=subprocess.run(['systemctl','--user',kind,'--all','phase*','--no-legend'],check=True,capture_output=True,text=True)
        assert not units.stdout.strip(),units.stdout
    observation['stop_status']=STATE
    observation['formal_summary_source']='observed_formal; checkpoint is the preserved pre-recovery observation at batch end'
    historical=[]
    for path in sorted(OUT.glob('*_EVICTION.json')):
        data=read(path)
        copies=[r for g in data['checked'] for r in g['copies']]
        assert data['released_allocated_bytes']==sum(r['allocated'] for r in copies)
        historical.append(dict(release=data['release'],manifest=path.name,copies=copies))
    old=read(OUT/'v1305_TRANSPORT_VERIFIED.json')
    historical.append(dict(release=old['release'],manifest='v1305_TRANSPORT_VERIFIED.json',copies=old['copies']))
    all_copies=[x for g in historical for x in g['copies']]
    assert len(all_copies)==len({(r['device'],r['inode']) for r in all_copies})==32
    assert all(not (R/r['path']).exists() for r in all_copies)
    allocated=sum(r['allocated'] for r in all_copies)
    assert allocated==192909312
    temp_receipts=[p.parent/'formal_sync/REMOTE_CLOSURE.json' for p in owners if (p.parent.name,p.parent.parent.name)!=('batch02_01','PSF')]
    temp_receipts += [PRIEST,OUT/'psf_index_sync/REMOTE_CLOSURE.json',OUT/'v1305_restore_sync/REMOTE_CLOSURE.json']
    temporary={str(p.relative_to(R)):read(p)['reclaimed_allocated_bytes'] for p in temp_receipts}
    temporary['PCBF partial readback']=read(OUT/'PCBF_NEW_TRANSPORT_CLEANUP.json')['allocated']
    totals={k:dict(Counter(v.values())) for k,v in observation['observed_formal']['per_method'].items()}
    coverage=Counter(sum(v[t]!='UNEXECUTED' for v in observation['observed_formal']['per_method'].values()) for t in read(BATCH/'COHORT.json')['tasks'])
    d=dict(checked=observation['checked'],status=STATE,phase_services_active=0,phase_timers=0,
      recorded_phase_child_identities_checked=len(identities),formal_running=0,formal_enqueued_for_restart=0,
      latest_formal_denominator=48,latest_per_method=totals,latest_verified_formal=rows,
      latest_tasks_by_number_of_methods_executed=dict(coverage),formal_remote_proofs=[str(p.relative_to(R)) for p in owners],
      original_common120=read(R/'runs/manual_dec01_memory_comparison/CHECKPOINT_RETAINED_AB.json')['common120'],
      prior_matched48=dict(whole=0,valid_refusals=11,technical=9,unexecuted=28,release=read(PREVIOUS/'OVERNIGHT_ARCHIVE_LEDGER_REMOTE_CLOSURE.json')['release_url']),
      mechanism20=dict(whole=8,pairs=8,paired_whole=[2,2],new_assignments=8,new_executed=0),
      priest_qualification=dict(fixed_stop_recorded=2200,fixed_stop_replayed=2200,fixed_audit=True,
                                overall=read(R/'runs/manual_dec02_batch_priest/NIGHT_QUALIFICATION.json'),release=read(PRIEST)['release_url']),
      keep=['all original formal records, independent audits and numerical replay records','frozen source and current inputs',
            'anchor inventory and alias texts','result, release, index and per-file cleanup receipts','tracked files and unresolved historical copies'],
      historical_cleanup=historical,released_preexisting_allocated_bytes=allocated,
      temporary_publication_cleanup_allocated=temporary,temporary_cleanup_excluded_from_historical_savings=True,
      study_restarts=0,new_simulation_steps=0,new_numerical_replays=0)
    save_same(OUT/'STOP_LEDGER.json',enc(d))
    write(BATCH/'LATEST_OBSERVED.json',observation)
    current=R/'CURRENT_EXPERIMENT.json'
    status=read(current)
    status.update(status=STATE,dec02_repaired_batch_observed=observation,dec02_stop_ledger=str((OUT/'STOP_LEDGER.json').relative_to(R)))
    status['dec02_repaired_batch'].update(formal_started=4,formal_running=0,status=STATE,qualification_passed_by_method={'PSF':True,'PCBF':True,'SCCR':True,'PRIEST':False},formal_closed=4,actual_new_source_qualification_passed=False)
    write(current,status)
    handoff=R/'runs/v2152_weekend_research_program/LATEST_HANDOFF.md'
    handoff.write_text('# Phase 已按用户要求停止 · 2026-12-02\n\n当前运行 0，接力 0。最新批 4/48 已远端核验，4 项有效拒绝，44 项未执行。\n\n[停机账本](../manual_dec02_stop_archive/STOP_LEDGER.json) · [整线复盘](../../docs/PHASE_STOP_REVIEW_20261202.md)\n')
    with (R/'RESEARCH_STATUS.md').open('a') as log:
        log.write('\n## 2026-12-02 · 用户停止全部 Phase 实验\n\n最新批 4/48 完成记录、重放、独审及远端回读，全部有效拒绝，44 项未执行，后台 0。前一独立批 20/48；原表 83/120。历史传输副本释放 192,909,312 B。[停机复盘](docs/PHASE_STOP_REVIEW_20261202.md) · [账本](runs/manual_dec02_stop_archive/STOP_LEDGER.json)\n')
    return owners


def publish():
    if not (OUT/'STOP_LEDGER.json').exists():
        owners=ledger()
    else:
        owners=[R/p for p in read(OUT/'STOP_LEDGER.json')['formal_remote_proofs']]
    supporting=[BATCH/'BATCH_COMPLETION.json',BATCH/'FAIRNESS_AUDIT.json',BATCH/'TASKS_METHODS_LOCKED.json',
                BATCH/'METHOD_VERSIONS.json',BATCH/'LATEST_OBSERVED.json',PREVIOUS/'OVERNIGHT_SUMMARY.md',
                PREVIOUS/'OVERNIGHT_ARCHIVE_LEDGER_REMOTE_CLOSURE.json',PRIEST,
                R/'runs/manual_dec01_memory_comparison/CHECKPOINT_RETAINED_AB.json']
    for p in owners:
        supporting.extend([p,p.parent/'AFTERNOON_FORMAL_RESULT.json',p.parent/'POST_ARCHIVE_VERIFICATION.json'])
    supporting.extend(BATCH.glob('parallel_archive_*.bin'))
    supporting.extend([BATCH/'parallel_qualify_PRIEST.bin',BATCH/'parallel_failure_PRIEST.bin'])
    scripts=list(Path(__file__).resolve().parent.glob('*.py'))
    metadata=list(OUT.glob('*.json'))+[OUT/'psf_index_sync/REMOTE_CLOSURE.json',OUT/'v1305_restore_sync/REMOTE_CLOSURE.json']
    paths=lambda files:sorted({str(p.relative_to(R)) for p in files})
    code=paths([DOC,*metadata,*scripts,*owners,*[p.parent/'POST_ARCHIVE_VERIFICATION.json' for p in owners],PRIEST,BATCH/'LATEST_OBSERVED.json'])
    members=paths([R/n for n in code]+supporting+[R/'docs/STATIC_ACCEPTANCE_V657_REPORT.md',R/'docs/RPCCR_REACTIVE_CONTINUATION_V807_REPORT.md', R/'docs/FAIR_COMPARISON_MECHANISM_ACTION_20261127.md',R/'docs/paper_ras/working_20261126/COMMON_RESULTS_20261127.md'])
    enable_transport()
    receipt=publish_fresh(root=OUT/'review_sync',tag='phase-dec02-stopped-line-review-20261202',code=code,members=members,
            summary=dict(commit_message='Record Phase stop, original outcomes and verified storage recovery',release_name='Phase stopped · results, archive receipts and disk recovery',
            release_body='Stopped at user request. Four verified refusals, zero arrivals, 44 unexecuted in the final matched cohort. Separate prior denominators, restore links and exact cleanup manifests are included.'))
    assert receipt['all_actual_Git_block_member_whole_index_SHA'] and receipt['members']==len(members)+1
    print(receipt['release_url'],receipt['commit'],receipt['members'],flush=True)


if __name__=='__main__':
    assert os.sched_getaffinity(0)=={5}
    publish()
