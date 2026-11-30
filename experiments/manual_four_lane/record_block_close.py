"""Close a sealed physical prefix into its one pre-reserved record file."""

from hashlib import sha256
from pathlib import Path

from experiments.manual_four_lane.record_blocks import STATE_FIELDS, Writer, stream_bound
from experiments.manual_four_lane.record_block_reader import Reader


KEY = 'canonical-physical-prefix'
BLOCK = 4096
SHAPES = dict(qpos=(20,),qvel=(19,),ctrl=(11,),mocap_pos=(1,3),mocap_quat=(1,4),time=(),
              clearance=(),self_margin=())


def allocation(size):
    return (size+BLOCK-1)//BLOCK*BLOCK+3*BLOCK


def case_bound():
    from experiments.manual_four_lane.compact_applied_journal import journal_bound
    from experiments.manual_four_lane.record_failure_contacts import reserved_bytes
    from experiments.v2302_integrated_psf_capability.capacity import NORMAL_POOL
    from experiments.v2302_integrated_psf_capability.terminal_budget import BYTES
    from experiments.v2333_manual_four_cpu.budget import TASK

    parts = dict(packed_physical_aligned_hold=allocation(stream_bound()),exception_cold_hold=reserved_bytes(),
                 compact_journal=journal_bound(60000),original_normal_pool=NORMAL_POOL,original_terminal=BYTES,
                 independent_byte_audit=16384,original_error_metadata=65536,remaining_small_file_allowance=262144)
    if sum(parts.values())>TASK:
        raise ValueError('PACKED_PHYSICAL_FULL_CASE_EXCEEDS_ORIGINAL_TASK_CAP')
    return parts


def fixed_stop_candidate_bound():
    """Fixed-stop qualification arithmetic only; no formal navigation claim.

    Includes the old independent exception hold. The normal pool contains
    depth and console bytes rather than adding them a second time. Actual
    lifecycle integration and a full list of normal writers remain required.
    """
    from experiments.manual_four_lane_batch.depth_capacity import recorded_frame_bound
    from experiments.manual_four_lane.compact_applied_journal import journal_bound
    from experiments.v2302_integrated_psf_capability.capacity import NORMAL_POOL
    from experiments.v2302_integrated_psf_capability.terminal_budget import BYTES
    from experiments.v2333_manual_four_cpu.budget import TASK
    native, scans = 2200 + 200, (2200 + 200)//5 + 3
    physical = allocation(stream_bound(native, scans))
    parts = dict(packed_physical_aligned_hold=physical,
                 exception_cold_hold=case_bound()['exception_cold_hold'],
                 compact_journal=journal_bound(native),
                 original_normal_pool=NORMAL_POOL, original_terminal=BYTES,
                 independent_byte_audit=16384, original_error_metadata=65536,
                 remaining_small_file_allowance=262144)
    if sum(parts.values()) > TASK:
        raise ValueError('FIXED_STOP_QUALIFICATION_CAPACITY_EXCEEDS_TASK_CAP')
    return dict(parts, native=native, scans=scans, total=sum(parts.values()),
                task_cap=TASK, margin=TASK-sum(parts.values()),
                depth_inside_normal_pool=recorded_frame_bound(native),
                formal_navigation_capacity_qualified=False,
                complete_writer_lifecycle_qualified=False)


def reserve(quota):
    if quota.grant is not None or KEY in quota.holds:
        raise ValueError('PACKED_PHYSICAL_REQUIRES_COLD_RESERVATION')
    quota.hold(KEY,allocation(stream_bound()))


def save(quota,vehicle,np,initial,*,actual_sealed,canonical_gap):
    if (actual_sealed is not True or quota.grant is not None or quota.spending
            or quota.holds.get(KEY)!=allocation(stream_bound())):
        raise ValueError('PACKED_PHYSICAL_REQUIRES_QUIESCENT_FULL_HOLD')
    n = len(vehicle.rows)
    if (len(vehicle.commands)<n or len(vehicle.contacts)<n+1
            or (not canonical_gap and (vehicle.count!=n or len(vehicle.commands)!=n or len(vehicle.contacts)!=n+1))):
        raise ValueError('PACKED_PHYSICAL_ACTUAL_COUNT_MISMATCH')
    names = tuple(k for k,_ in STATE_FIELDS)
    trace_keys = (*names,'clearance','self_margin')
    paths = Path(vehicle.out)
    if paths!=quota.output/'physics':
        raise ValueError('PACKED_PHYSICAL_WRITER_OUTPUT_SCOPE')
    path = quota.output/'PHYSICAL_RECORDS.blocks'
    state_digests = {k:sha256() for k in trace_keys}
    initial_digests = {}

    def state(values,keys):
        if set(values)!=set(keys):
            raise ValueError('PACKED_PHYSICAL_STATE_FIELDS')
        components = []
        for k in keys:
            arr = np.asarray(values[k])
            if arr.dtype.str!='<f8' or arr.shape!=SHAPES[k] or not np.isfinite(arr).all():
                raise ValueError('PACKED_PHYSICAL_STATE_DTYPE_OR_SHAPE:'+k)
            raw = arr.tobytes()
            if keys==names:
                initial_digests[k] = sha256(raw).hexdigest()
            else:
                state_digests[k].update(raw)
            components.append(raw)
        return b''.join(components)

    # The original output boundary still intercepts every physical write.
    # One census under the cold hold; quiescent, cumulative byte debit after it.
    quota.admit(0,'PACKED_PHYSICAL_QUIESCENT_CENSUS')
    previous = quota.charge_write
    debited = 0

    def charge(target,size):
        nonlocal debited
        if (Path(target)!=path or type(size) is not int or size<0 or KEY not in quota.spending
                or quota.grant is not None or path.is_symlink()):
            raise ValueError('PACKED_PHYSICAL_FOREIGN_CLOSE_WRITE')
        debited += size
        if debited>quota.holds[KEY]:
            raise ValueError('PACKED_PHYSICAL_PREHELD_ALLOCATION_EXHAUSTED')

    with quota.spend(KEY):
        quota.charge_write = charge
        writer = None
        try:
            writer = Writer(path)
            writer.initial(state(initial,names),vehicle.contacts[0])
            cursor = 0
            for index in range(n+1):
                if index:
                    i=index-1
                    writer.native(index,state(vehicle.rows[i],trace_keys),vehicle.commands[i],vehicle.contacts[index])
                while cursor<len(vehicle.sensor_rows) and vehicle.sensor_rows[cursor]['native_tick']==index:
                    writer.scan(vehicle.sensor_rows[cursor])
                    cursor += 1
            if cursor!=len(vehicle.sensor_rows):
                raise ValueError('PACKED_PHYSICAL_UNACCOUNTED_SENSOR')
            receipt = writer.close()
        finally:
            quota.charge_write = previous
            if writer is not None and not writer.closed:
                writer.stream.close()
    if debited!=receipt['bytes']+8192 or path.stat().st_blocks*512>quota.holds[KEY]:
        raise ValueError('PACKED_PHYSICAL_CHARGED_AND_ACTUAL_BYTES')
    index = Reader(path,receipt)
    for key, expected in state_digests.items():
        actual = sha256()
        for raw in index.state_fields(key,full=False):
            actual.update(raw)
        if actual.digest()!=expected.digest():
            raise ValueError('PACKED_PHYSICAL_FULL_TRACE_BITS:'+key)
    for key, expected in initial_digests.items():
        if sha256(next(index.state_fields(key,full=True))).hexdigest()!=expected:
            raise ValueError('PACKED_PHYSICAL_INITIAL_BITS:'+key)
    quota.release(KEY)
    return dict(receipt,canonical_complete=not canonical_gap,
                charged_bytes=debited,initial_field_sha256=initial_digests,
                original_trace_field_sha256={k:h.hexdigest() for k,h in state_digests.items()})
