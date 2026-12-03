"""Finite four-CPU task queues with source recovery and serial evidence closure."""
from collections import Counter
from datetime import datetime
import importlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

from experiments.manual_dec03c_batch_repair.namespace import HERE, OUT, R, encoded, save

METHODS = ('PSF', 'PCBF', 'SCCR', 'PRIEST')
COMBINED_CAP = 76*1024**3
ZONE = ZoneInfo('Asia/Shanghai')


def read(path):
    return json.loads(path.read_bytes())


def replace(path, value):
    temporary = path.with_name('.'+path.name+'.'+str(os.getpid()))
    save(temporary, encoded(value))
    temporary.replace(path)


def roots():
    from experiments.manual_dec01_memory import night
    return {m: R/'runs'/night.ROOTS[m] for m in METHODS}


def checkpoint(stage, failures):
    from experiments.manual_dec01_memory import night
    from experiments.manual_dec02_monitor.checkpoint import owned

    counts = Counter()
    methods = {}
    for method, root in roots().items():
        rows = {}
        for task in night.IDS:
            owner = root/'assignments'/method/task
            remote = owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json'
            if remote.is_file():
                receipt = read(remote)
                result = read(owner/'AFTERNOON_FORMAL_RESULT.json')
                assert receipt['all_actual_Git_block_member_whole_index_SHA']
                assert receipt['snapshot_sha256'] == result['snapshot_sha256']
                value = result['classification']
            elif (owner/'COMPLETION.json').is_file():
                value = 'CLOSED_LOCAL'
            elif (owner/'PILOT_ONCE_CLAIM.json').is_file():
                value = 'RUNNING' if (owner/'OWNED_CHILD.json').is_file() and owned(owner/'OWNED_CHILD.json')['live'] else 'CLAIMED_UNCLOSED'
            else:
                value = 'UNEXECUTED'
            rows[task] = value
            counts[value] += 1
        qualification = root/'NIGHT_QUALIFICATION.json'
        methods[method] = dict(cpu=night.LANES[method], tasks=rows,
            qualification=read(qualification) if qualification.is_file() else None)
    snapshot = dict(checked=datetime.now(ZONE).isoformat(), stage=stage,
        registry_sha256=night.sha(night.REGISTRY) if night.REGISTRY.exists() else None,
        denominator=48, counts=dict(counts), per_method=methods, failures=failures,
        new_start_cutoff=datetime.fromtimestamp(night.CUTOFF, ZONE).isoformat(),
        latest_close=datetime.fromtimestamp(night.CLOSE, ZONE).isoformat(),
        previous_cohort=dict(closed=20, whole=0, valid_refusal=11, technical=9, unexecuted=28),
        formal_arrivals=sum(v == 'WHOLE_ARRIVAL' for m in methods.values() for v in m['tasks'].values()))
    replace(OUT/'LATEST_CHECKPOINT.json', snapshot)
    return snapshot


def invoke(label, operation, arguments=(), method=None, failures=None):
    from experiments.manual_dec01_memory import night
    from experiments.manual_four_lane.group_owner import identity, quiesce

    env = dict(os.environ)
    if method:
        env.update(PHASE_BATCH_SOURCE='matched-'+method.lower(),
                   PHASE_UNIFIED_PSF_ROOT='batch-matched-'+method.lower())
    path = OUT/(label+'.bin')
    with path.open('xb') as stream:
        child = subprocess.Popen([sys.executable, '-B', '-m', __spec__.name,
                                  operation, *arguments], cwd=R, env=env,
                                 stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
        save(OUT/(label+'.child.json'), encoded(identity(child.pid)))
        latest = time.monotonic()
        try:
            while child.poll() is None:
                if time.time() >= night.CLOSE:
                    quiesce(child)
                    raise TimeoutError('BATCH_CALENDAR_CLOSE')
                if time.monotonic()-latest >= 300:
                    checkpoint(label, failures or {})
                    latest = time.monotonic()
                time.sleep(.5)
        except BaseException:
            quiesce(child)
            raise
        stream.flush()
        os.fsync(stream.fileno())
    print(label, 'closed', child.returncode, datetime.now(ZONE).isoformat(), flush=True)
    return child.returncode


def initialize():
    from experiments.manual_dec01_memory import cohort, night
    from experiments.manual_four_lane.group_owner import identity

    night.check_service()
    assert os.environ.get('PHASE_DEC02_REPAIR_VIEW') == '1'
    assert not (OUT/'BATCH_ONCE.json').exists()
    save(OUT/'BATCH_ONCE.json', encoded(dict(identity(os.getpid()), attempts=1,
        finite_assignments=48, cutoff=night.CUTOFF, close=night.CLOSE,
        prior_cohort_preserved=True, prior_once_reopened=False)))
    save(cohort.REGISTRY, encoded(cohort.build()))
    # The numerical-free regression ran before constructing this source view.
    # Its recorded originals and exact changes are included in each snapshot.
    for method in METHODS:
        if invoke('prepare_'+method, 'prepare', [method], method):
            raise RuntimeError('NEW_SOURCE_PREPARATION_FAILED:'+method)
    save(night.VERSIONS, encoded(night.versions()))
    night.verify_versions()
    checkpoint('ALL_FOUR_SOURCES_FROZEN', {})


def prepare(method):
    from experiments.manual_dec01_memory import night
    from experiments.manual_four_lane_batch.prepare import main
    night.prepare(method)
    main()


def publish_source(method):
    from experiments.manual_dec01_memory import night
    from experiments.manual_dec01_remaining.recover_publication import publish_fresh
    from experiments.manual_four_lane.source_snapshot import load_snapshot
    root = roots()[method]
    snapshot = root/'FROZEN_SOURCE_INPUTS.json.gz'
    selected = [p for p in root.rglob('*') if p.is_file()]
    selected.extend([night.REGISTRY, night.COHORT, night.VERSIONS,
                     OUT/'SOURCE_VIEW.json', OUT/'SAVED_INPUT_REGRESSION.json', HERE/'PROTOCOL.md'])
    selected.extend(HERE.glob('*.py'))
    selected.extend((OUT/'source_view').glob('*.py'))
    names = sorted({str(p.relative_to(R)) for p in selected})
    proof = publish_fresh(root=root.with_name(root.name+'_source_sync'),
        tag='phase-dec03c-batch-'+method.lower()+'-source', code=names, members=names,
        source_snapshot=snapshot, summary=dict(snapshot_sha256=night.sha(snapshot),
            commit_message='Freeze repaired batch '+method+' complete source',
            release_name=method+' repaired batch frozen source',
            release_body='Recoverable private source view, original dependencies and exact task registry.'))
    assert proof['all_actual_Git_block_member_whole_index_SHA']
    proof.update(every_actual_remote_block_member_whole_index_SHA=True,
                 actual_source_files=len(load_snapshot(snapshot)['files']))
    save(root/'ACTUAL_INPUT_RECOVERY.json', encoded(proof))
    return proof


def qualify(method):
    from experiments.manual_dec01_memory import night, overnight
    from experiments.manual_dec01_remaining import afternoon_stop, afternoon_ready
    night.check_service()
    night.verify_versions()
    # Fresh tags for this new batch, using the original verified publishers.
    def current(publisher):
        def publish(**arguments):
            arguments['tag'] = arguments['tag'].replace('dec02-matched-', 'dec02-batch-')
            return publisher(**arguments)
        return publish
    afternoon_stop.publish = current(afternoon_stop.publish)
    afternoon_ready.publish_fresh = current(afternoon_ready.publish_fresh)
    return int(not overnight.qualify(method))


def reserve(methods):
    from experiments.manual_dec01_memory import night
    night.check_service()
    night.verify_versions()
    size = night.live_capacity(methods)
    if size['peak'] > COMBINED_CAP:
        raise ValueError('AUTHORIZED_76GIB_FULL_GROUP_RESERVATION')
    for method in methods:
        single = night.live_capacity([method])
        if single['peak'] > single['cap']:
            raise ValueError('ORIGINAL_PER_LANE_GLOBAL_RESERVATION:'+method)
    return dict(size, cap=COMBINED_CAP, per_lane_caps_preserved=True,
                source_versions_sha256=night.sha(night.VERSIONS),
                registry_sha256=night.sha(night.REGISTRY))


def execute_formal(methods, task):
    from experiments.manual_dec01_memory import night
    from experiments.manual_four_lane import group_owner
    from experiments.v2302_integrated_psf_capability import assembly
    from experiments.manual_dec02_monitor.parallel_group import mask_outputs, validate_scope

    prepared = {}
    original_preflight = group_owner.preflight
    original_namespace = assembly.namespace
    original_reserve = night.reserve
    outputs = {m: roots()[m]/'assignments'/m/task/'actual' for m in methods}

    def preflight(method, assignment):
        result = original_preflight(method, assignment)
        validate_scope(result, assignment, outputs[method])
        prepared[method] = result
        return result

    def bound(active):
        receipt = reserve(active)
        if set(prepared) != set(active):
            raise ValueError('ALL_ACTIVE_LANES_REQUIRE_FRESH_PREFLIGHT')
        for method, row in prepared.items():
            for other, path in outputs.items():
                if other == method:
                    continue
                if any((R/name).resolve().is_relative_to(path) for name in row[1]['files']):
                    raise ValueError('MASKED_OUTPUT_IS_SOURCE_INPUT')
                if any((R/alias['target']).is_relative_to(path) for alias in row[1]['aliases'].values()):
                    raise ValueError('MASKED_OUTPUT_IS_ALIAS_INPUT')
        destination = OUT/(task+'_GROUP_CAPACITY.json')
        if not destination.exists():
            save(destination, encoded(dict(receipt, active_methods=list(active),
                cpu_by_method={m:night.LANES[m] for m in active},
                masked_outputs={m:str(path.relative_to(R)) for m,path in outputs.items()})))
        return receipt

    def namespace(root, entry, output):
        assert output in outputs.values()
        omitted = [p for p in outputs.values() if p != output]
        for path in omitted:
            path.mkdir(exist_ok=True)
        return mask_outputs(original_namespace(root, entry, output), omitted)

    os.environ['PHASE_UNIFIED_PSF_ROOT'] = 'batch-matched-group'
    group_owner.preflight = preflight
    assembly.namespace = namespace
    night.reserve = bound
    try:
        return group_owner.run(None, batch_assignments=dict.fromkeys(methods, task))
    finally:
        group_owner.preflight = original_preflight
        assembly.namespace = original_namespace
        night.reserve = original_reserve


def archive_formal(method, task):
    from experiments.manual_dec01_remaining.afternoon_formal import close
    from experiments.manual_dec02_monitor.verify_formal import verify
    root = roots()[method]
    owner = root/'assignments'/method/task
    close(root, method, task)
    proof = verify(owner)
    if proof['raw_record'].get('full_record_verification_failed'):
        raise ValueError('POST_ARCHIVE_FULL_RECORD_VERIFICATION_FAILED')
    save(owner/'POST_ARCHIVE_VERIFICATION.json', encoded(proof))
    print(json.dumps(proof, sort_keys=True), flush=True)


def archive_failure(method):
    from experiments.manual_dec01_remaining.recover_publication import publish_fresh
    root = roots()[method]
    paths = [p for p in root.rglob('*') if p.is_file() and not p.is_symlink()
             and not {'tmp','cache','analytical_cache','__pycache__'}.intersection(p.relative_to(root).parts)
             and not any(part.endswith('_sync') for part in p.relative_to(root).parts)]
    code = [root/'NIGHT_QUALIFICATION.json', HERE/'supervisor.py']
    return publish_fresh(root=root.with_name(root.name+'_qualification_failure_sync'),
        tag='phase-dec03c-batch-'+method.lower()+'-qualification-failure',
        code=[str(p.relative_to(R)) for p in code],
        members=sorted({str(p.relative_to(R)) for p in [*paths,*code]}),
        summary=dict(snapshot_sha256=read(root/'SOURCE_FREEZE.json')['snapshot_sha256'],
            commit_message='Retain repaired batch '+method+' qualification failure',
            release_name=method+' repaired batch qualification failure',
            release_body='Actual failed qualification retained with its complete available evidence.'))


def run():
    from experiments.manual_dec01_memory import night
    failures = {}
    ready = []
    initialize()

    def can_start():
        return time.time() < night.CUTOFF and time.time()+5410 < night.CLOSE

    def formal(methods, task):
        if not methods or not can_start():
            return
        code = invoke('formal_'+task, 'formal', [task,*methods], failures=failures)
        for method in methods:
            owner = roots()[method]/'assignments'/method/task
            if not (owner/'COMPLETION.json').is_file():
                failures[method] = dict(stage='formal_owner', task=task, returncode=code)
                ready.remove(method)
                continue
            archive_code = invoke('archive_'+method+'_'+task, 'archive', [method,task], failures=failures)
            if archive_code:
                failures[method] = dict(stage='formal_archive', task=task, returncode=archive_code)
                ready.remove(method)
        checkpoint('FORMAL_WAVE_CLOSED_'+task, failures)

    for method in METHODS:
        if not can_start():
            break
        code = invoke('publish_'+method, 'publish', [method], method, failures)
        if code:
            failures[method] = dict(stage='source_recovery', returncode=code)
            checkpoint('SOURCE_RECOVERY_FAILED_'+method, failures)
            continue
        code = invoke('qualify_'+method, 'qualify', [method], method, failures)
        if code:
            failures[method] = dict(stage='same_source_qualification', returncode=code)
            invoke('qualification_failure_'+method, 'failure', [method], method, failures)
        else:
            ready.append(method)
            formal([method], night.IDS[0])
        checkpoint('QUALIFICATION_CLOSED_'+method, failures)
    for task in night.IDS[1:]:
        if not ready or not can_start():
            break
        formal(list(ready), task)
    result = checkpoint('BATCH_CLOSED', failures)
    save(OUT/'BATCH_COMPLETION.json', encoded(result))


def main(arguments):
    operation, *values = arguments
    from experiments.manual_four_lane import publish as transport
    api = transport.api
    def fresh(route, *, value=None):
        if value is not None:
            return api(route, value=value)
        separator = '&' if '?' in route else '?'
        return transport.readonly(lambda:api(route+separator+'phase_read='+str(time.time_ns())), [])
    transport.api = fresh
    if operation == 'run':
        run()
    elif operation == 'prepare':
        prepare(values[0])
    elif operation == 'publish':
        publish_source(values[0])
    elif operation == 'qualify':
        return qualify(values[0])
    elif operation == 'formal':
        return execute_formal(values[1:], values[0])
    elif operation == 'archive':
        archive_formal(*values)
    elif operation == 'failure':
        archive_failure(values[0])
    else:
        raise ValueError(operation)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
