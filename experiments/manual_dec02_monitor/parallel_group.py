"""Run two same-source-view lanes under one real Phase storage reservation."""
import sys

from experiments.manual_dec01_memory import night
from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.manual_four_lane_batch.production_capacity import task_limit

ROOT = night.REGISTRY.parent
CAPACITY = ROOT/'CAPACITY_AMENDMENT_76GIB.json'
COMPATIBLE = ({'SCCR', 'PRIEST'}, {'PSF', 'PCBF'})


def reserve(methods):
    night.check_service()
    night.verify_versions()
    capacity = night.live_capacity(methods)
    if capacity['peak'] <= capacity['cap']:
        return capacity

    grant = night.read(CAPACITY)
    selected = set(methods)
    if (selected not in COMPATIBLE or grant['scope'] != 'DEC02_MATCHED_FOUR'
            or grant['registry_sha256'] != night.sha(night.REGISTRY)
            or grant['original_source_versions_sha256'] != night.sha(ROOT/'METHOD_VERSIONS.json')
            or grant['observer_source_versions_sha256'] != night.sha(ROOT/'FILTER_OBSERVER_METHOD_VERSIONS.json')
            or grant['cutoff'] != night.CUTOFF or grant['close'] != night.CLOSE
            or grant['previous_global_cap_bytes'] != capacity['cap']
            or grant['authorized_global_cap_bytes'] != 76*1024**3
            or grant['task_limits_bytes'] != {method:task_limit(method) for method in night.LANES}
            or grant['root_reserve_bytes'] != night.ROOT_RESERVE
            or grant['transport_reserve_bytes'] != night.TRANSPORT):
        raise ValueError('Verified joint capacity grant is missing or changed')

    expanded = grant['authorized_global_cap_bytes']
    # Each scientific writer keeps its original quota. Give it a mount view
    # that excludes only the other active lane's actual output. The group
    # owner sees the full disk and reserves both original worst-case slices.
    for method in selected:
        single = night.live_capacity([method])
        if single['peak'] > single['cap']:
            raise ValueError('The original per-lane filesystem reservation must fit')
    if capacity['peak'] > expanded:
        raise ValueError('The combined reservation exceeds the approved cap')
    return dict(capacity, cap=expanded, capacity_grant_sha256=night.sha(CAPACITY),
                lane_quota_accounting='exclude_other_lane_actual_only')


def mask_outputs(command, omitted):
    args = list(command)
    index = args.index('--chdir')
    for path in omitted:
        args[index:index] = ['--size', '4096', '--tmpfs', str(path), '--remount-ro', str(path)]
        index += 6
    return args


def validate_scope(prepared, assignment, output):
    c, core, *_ = prepared
    if (c.TASK_ID != assignment or c.O/'actual' != output or output.resolve() != output
            or not output.is_relative_to(night.R/'runs')):
        raise ValueError('Foreign lane output')
    for name in core['files']:
        if (night.R/name).is_relative_to(output):
            raise ValueError('Cannot mask a frozen source member')
    for alias in core.get('aliases', {}).values():
        if (night.R/alias['target']).is_relative_to(output):
            raise ValueError('Cannot mask a frozen alias target')


def run(arguments):
    from experiments.manual_four_lane import group_owner
    from experiments.v2302_integrated_psf_capability import assembly

    if len(arguments) != 4 or any(not v.startswith('--batch-') for v in arguments[::2]):
        raise ValueError('Two registered formal methods required')
    assignments = {key.removeprefix('--batch-').upper():value
                   for key,value in zip(arguments[::2], arguments[1::2], strict=True)}
    if set(assignments) not in COMPATIBLE or len(set(assignments.values())) != 1:
        raise ValueError('One matched task in two compatible lanes required')
    task = next(iter(assignments.values()))
    if task not in night.IDS:
        raise ValueError('Unregistered task')
    prepared = {}
    preflight = group_owner.preflight
    namespace = assembly.namespace
    original_reserve = night.reserve
    active_outputs = {}
    actual_reservation = None

    def verify(method, assignment):
        row = preflight(method, assignment)
        prepared[method] = row
        return row

    def check(methods):
        nonlocal actual_reservation
        selection = reserve(methods)
        if 'capacity_grant_sha256' in selection:
            if set(prepared) != set(methods):
                raise ValueError('Group active set differs from preflight')
            active_outputs.clear()
            for method, row in prepared.items():
                output = row[0].O/'actual'
                validate_scope(row, task, output)
                active_outputs[method] = output
            for method,row in prepared.items():
                other, = (p for m,p in active_outputs.items() if m!=method)
                if any((night.R/name).resolve().is_relative_to(other) for name in row[1]['files']):
                    raise ValueError('The lane depends on a masked output')
                if any((night.R/alias['target']).is_relative_to(other)
                       for alias in row[1].get('aliases', {}).values()):
                    raise ValueError('The lane depends on a masked alias')
            actual_reservation=selection
        return selection

    def isolate(root, entry, output):
        command = namespace(root, entry, output)
        if actual_reservation is None:
            return command
        if output not in active_outputs.values():
            raise ValueError('Expected an output from the preflight group')
        omitted = [p for p in active_outputs.values() if p!=output]
        receipt=ROOT/(task+'_'+'_'.join(sorted(active_outputs))+'_JOINT_CAPACITY.json')
        if not receipt.is_file():
            save(receipt,enc(dict(actual_reservation,task=task,outputs={
                m:str(p.relative_to(root)) for m,p in active_outputs.items()},
                cpu_by_method={m:night.LANES[m] for m in active_outputs})))
        for path in omitted:
            path.mkdir(exist_ok=True)
        return mask_outputs(command, omitted)

    night.reserve = check
    group_owner.preflight = verify
    assembly.namespace = isolate
    try:
        return group_owner.run(None,batch_assignments=assignments)
    finally:
        night.reserve = original_reserve
        group_owner.preflight = preflight
        assembly.namespace = namespace

if __name__ == '__main__':
    raise SystemExit(run(sys.argv[1:]))
