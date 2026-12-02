"""Saved-source comparison review; never a vehicle or algorithm qualification."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import time
from zoneinfo import ZoneInfo

from experiments.manual_four_lane.source_snapshot import load_snapshot

R = Path(__file__).resolve().parents[2]
OUT = R/'runs/manual_dec02_four_continuation'
REPORT = OUT/'NEXT_WAVE_SCIENCE_REVIEW.json'
DOC = R/'docs/PHASE_NEXT_WAVE_SCIENCE_REVIEW_20261202.md'
METHODS = ('PSF', 'PCBF', 'SCCR', 'PRIEST')
SHARED = (
    'experiments/manual_four_lane/navigation.py',
    'experiments/manual_four_lane/providers.py',
    'experiments/manual_four_lane/assembly.py',
    'experiments/v1288_baseline_interface/contract.py',
    'experiments/v2271_joined_initializer_recording_driver/nominal.py',
    'experiments/v2271_joined_initializer_recording_driver/geometry.py',
    'experiments/v2271_joined_initializer_recording_driver/physical_binding.py',
    'experiments/v2182_fairness_mechanism_diagnosis/shared_interface.py',
)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def compare_tasks(rows, reference):
    # These are the only method-specific fields; all scientific fields remain.
    omitted = {'method', 'run_id', 'run_root', 'output'}
    canonical = {k:v for k,v in reference.items() if k not in omitted}
    assert all({k:v for k,v in row.items() if k not in omitted} == canonical for row in rows)
    return sha256(json.dumps(canonical, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def prepare():
    assert os.sched_getaffinity(0) == {5}
    assert not REPORT.exists()
    inputs = {}

    def pinned(path):
        inputs[str(path.relative_to(R))] = digest(path)
        return read(path)

    cohort = R/'runs/manual_dec02_batch'
    registry_path = cohort/'TASKS_METHODS_LOCKED.json'
    registry = pinned(registry_path)
    versions = pinned(cohort/'METHOD_VERSIONS.json')
    overlay = pinned(cohort/'SOURCE_VIEW.json')['overlay']
    assert versions['registry_sha256'] == digest(registry_path)
    assert tuple(registry['methods']) == METHODS
    assert [row['task']['task_id'] for row in registry['tasks']] == [f'batch02_{i:02d}' for i in range(1,13)]
    sources, roots = {}, {}
    qualifications = {}
    for method in METHODS:
        root = roots[method] = R/('runs/manual_dec02_batch_'+method.lower())
        snap = root/'FROZEN_SOURCE_INPUTS.json.gz'
        inputs[str(snap.relative_to(R))] = digest(snap)
        assert digest(snap) == versions['methods'][method]['snapshot_sha256']
        sources[method] = load_snapshot(snap)
        ready = pinned(root/'READY_REMOTE_CLOSURE.json')
        recovered = pinned(root/'ACTUAL_INPUT_RECOVERY.json')
        qualification_path = (R/'runs/manual_dec02_resume/PRIEST_RESULT.json' if method == 'PRIEST'
                              else root/'NIGHT_QUALIFICATION.json')
        qualification = pinned(qualification_path)
        assert qualification['passed'] and qualification['snapshot_sha256'] == digest(snap)
        assert ready['all_actual_Git_block_member_whole_index_SHA'] and ready['snapshot_sha256'] == digest(snap)
        assert recovered['every_actual_remote_block_member_whole_index_SHA']
        qualifications[method] = dict(snapshot_sha256=digest(snap), ready_release=ready['release_url'],
                                      continued_after_preserved_failure=method == 'PRIEST')
    tasks, limits, counts = [], {}, Counter()
    for row in registry['tasks']:
        task = row['task']; tid = task['task_id']; actual = []
        for method in METHODS:
            owner = roots[method]/'assignments'/method/tid
            definition = pinned(owner/'PILOT_TASK.json')
            assert definition['method'] == method and definition['task_id'] == tid
            assert digest(owner/'PILOT_TASK.json') == sources[method]['files'][str((owner/'PILOT_TASK.json').relative_to(R))]
            actual.append(definition)
            limit = pinned(owner/'LIMITS_DRAFT.json')
            assert limit['maximum_round_s'] == 5400 and limit['close_reserve_s'] == 1200
            assert limit['maximum_actual_native'] == limit['maximum_replay_native'] == 60000
            assert limit['maximum_task_evidence_bytes'] == (16 if method == 'SCCR' else 14)*1024**3
            limits[method] = limit
        canonical_sha = compare_tasks(actual, task)
        counts[task['case_id']] += 1
        tasks.append(dict(task_id=tid, case_id=task['case_id'], phase=task['phase'],
                          direction=task['phase_design']['direction'], replicate=task['phase_design']['replicate'],
                          scientific_task_sha256=canonical_sha))
    assert len(counts) == 3 and set(counts.values()) == {4}
    common = {}
    for name in SHARED:
        values = {source['files'][name] for source in sources.values()}
        assert len(values) == 1
        physical = R/overlay[name]['physical'] if name in overlay else R/name
        assert digest(physical) == next(iter(values)), name
        inputs[str(physical.relative_to(R))] = digest(physical)
        common[name] = next(iter(values))
    # An actual mismatched phase is refused by the comparison used above.
    broken = dict(actual[0], phase=actual[0]['phase']+.001)
    rejected = False
    try:
        compare_tasks([broken, *actual[1:]], task)
    except AssertionError:
        rejected = True
    assert rejected
    pinned(R/'runs/manual_dec02_resume_diagnosis/SCIENTIFIC_VALUE_READBACK.json')
    pinned(OUT/'AUTHORIZATION.json')
    inputs[str(DOC.relative_to(R))] = digest(DOC)
    save(REPORT, dict(
        reviewed_at=datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
        decision='CONTINUE_FROZEN_ADAPTED_SYSTEM_COHORT_SUBJECT_TO_PER_TASK_ADMISSION',
        vehicle_qualification_granted_here=False, new_models=0, new_native_steps=0,
        current_attempts_repeated=0, source_versions=versions['methods'],
        registry_sha256=digest(registry_path), scientific_task_comparisons=48,
        tasks=tasks, shared_source_hashes=common, qualification_receipts=qualifications,
        original_resource_limits=limits, changed_phase_negative_rejected=rejected,
        pairing='Match method results by identical task_id, never by concurrent wave or completion time.',
        inference_scope='Twelve prespecified phases on three known routes in one scene family; adapted systems under the declared common supervisor.',
        claim_exclusions=['original algorithm ranking', 'published theorem validation', 'twelve independent unseen geometries',
                          'zero residual proves solver convergence', 'audit PASS proves goal arrival',
                          'technical censor or unexecuted slot is an observed algorithm refusal'],
        continuation_limits='Existing per-method evidence checks, source recovery, locks, capacity, clocks and PSF-only timeout exception still apply.',
        serial_publication_before_next_wave=True,
        analysis_plan=str(DOC.relative_to(R)), inputs_sha256=inputs))
    print(json.dumps(dict(report=str(REPORT.relative_to(R)), matched_task_definitions=48,
                          common_source_files=len(common), decision=read(REPORT)['decision'])))


def publish_before_next_wave():
    """Called only by the future host after the current group and archives close."""
    assert os.sched_getaffinity(0) == {5}
    report = read(REPORT)
    for name, expected in report['inputs_sha256'].items():
        assert digest(R/name) == expected, ('REVIEW_INPUT_CHANGED', name)
    assert report['decision'] == 'CONTINUE_FROZEN_ADAPTED_SYSTEM_COHORT_SUBJECT_TO_PER_TASK_ADMISSION'
    assert not report['vehicle_qualification_granted_here']
    from experiments.manual_dec02_resume.transport import install
    from experiments.manual_dec01_remaining.recover_publication import publish_fresh
    install()
    files = [Path(__file__).resolve(), Path(__file__).with_name('four.py'), DOC, REPORT,
             OUT/'SCIENCE_REVIEW_HOLD.json', OUT/'SCIENCE_REVIEW_RESUMED.json',
             R/'runs/manual_dec02_resume_diagnosis/SCIENTIFIC_VALUE_READBACK.json']
    names = [str(path.relative_to(R)) for path in files]
    scope = OUT/'science_review_sync'
    proof_path = OUT/'SCIENCE_REVIEW_REMOTE_CLOSURE.json'
    try:
        proof = publish_fresh(root=scope, tag='phase-dec02-next-wave-scientific-review',
            code=names, members=names, summary=dict(
                snapshot_sha256=report['registry_sha256'],
                snapshot_role='Task registry identity only; this is not a new numerical source',
                commit_message='Bind next Phase wave to matched-task comparison scope and analysis plan',
                release_name='Phase next-wave scientific review',
                release_body='48 definitions matched; common boundaries checked; adapted-system scope, censoring and pairing limitations declared before the next wave. No new simulation or qualification.'))
    except Exception:
        # At most the existing same-window byte transport recovery. Never a
        # second commit, push, source, physical attempt or extended deadline.
        once = scope/'PUBLICATION_ONCE.json'
        if proof_path.exists() or not once.exists() or not (scope/'RELEASE_RESPONSE.json').exists():
            raise
        if time.time()+120 >= read(once)['deadline_unix']:
            raise
        from experiments.manual_dec02_monitor.finish_parts import run as recover
        proof = recover(scope, proof_path)
    assert proof['all_actual_Git_block_member_whole_index_SHA']
    if not proof_path.exists():
        save(proof_path, proof)
    else:
        assert read(proof_path) == proof


if __name__ == '__main__':
    prepare()
