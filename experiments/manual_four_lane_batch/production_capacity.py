"""Finite source-specific reservation for the newly requested morning filters."""

from experiments.manual_four_lane_batch.batch_records import (
    BLOCK_RAW, ENTRY, HEADER, MAGIC, OPEN_DEBIT, SEALED_BYTES,
)
from experiments.manual_four_lane_batch.compact_paths import CHUNK, PATH_VALUES, PERIODIC_VALUES
from experiments.manual_four_lane_batch.depth_capacity import recorded_frame_bound
from experiments.manual_four_lane_batch.native_response import record_limits
from experiments.manual_four_lane_batch.progress_records import storage_bound
from experiments.manual_four_lane.record_block_close import case_bound
from experiments.v2333_manual_four_cpu.budget import (
    GroupBudget, LANES, ROOT_RESERVE, TRANSPORT, byte_count,
)

ROOT_NAME='manual_dec01_morning_filters'
REPAIRED_ROOT_NAME='manual_dec01_morning_approval_filters'
CAPACITY_ROOTS={ROOT_NAME,REPAIRED_ROOT_NAME}
REMAINING_SOURCES={'remaining-sccr':'manual_dec01_sccr16_production',
                   'remaining-priest':'manual_dec01_priest_production',
                   'remaining-priest-callback':'manual_dec01_priest_callback_production',
                   'remaining-priest-stream':'manual_dec01_priest_stream_production',
                   'remaining-priest-low-speed':'manual_dec01_priest_low_speed_production',
                   'remaining-priest-low-speed-dependency':'manual_dec01_priest_low_speed_dependency_production',
                   'remaining-priest-signed-origin':'manual_dec01_priest_signed_origin_production',
                   'remaining-priest-departure':'manual_dec01_priest_departure_production',
                   'remaining-priest-departure-profile':'manual_dec01_priest_departure_profile_production',
                   'remaining-priest-departure-straight':'manual_dec01_priest_departure_straight_production',
                   'remaining-priest-steering-transition':'manual_dec01_priest_steering_transition_production'}
REMAINING_METHODS={name:('SCCR' if key=='remaining-sccr' else 'PRIEST')
                   for key,name in REMAINING_SOURCES.items()}
from experiments.manual_dec01_memory import night
REMAINING_SOURCES.update(night.SOURCES)
REMAINING_METHODS.update(night.BY_ROOT)
TASK_BYTES=14*1024**3
SCCR_TASK_BYTES=16*1024**3
GLOBAL_BYTES=44*1024**3
QUERIES=11520
QUERY_METADATA_BYTES=256*1024
CONSOLE_BYTES=1024**3
SETUP_AND_OTHER_BYTES=256*1024**2


def bound():
    overhead=ENTRY.size+128+HEADER.size+32
    dictionary=(PERIODIC_VALUES+PATH_VALUES)*(BLOCK_RAW+2*overhead+2)
    normal=QUERIES*(QUERY_METADATA_BYTES+16*overhead)
    depth=QUERIES*(recorded_frame_bound(60000)['frame_bytes']+overhead)
    batch=OPEN_DEBIT+len(MAGIC)+SEALED_BYTES+BLOCK_RAW+dictionary+normal+depth
    old=case_bound()
    non_normal=sum(value for key,value in old.items() if key!='original_normal_pool')
    holds=dict(batch_record_bytes=batch,prediction_bytes=record_limits()['file_reservation_bytes'],
        progress_bytes=storage_bound(),console_bytes=CONSOLE_BYTES,
        setup_other_and_owner_bytes=SETUP_AND_OTHER_BYTES,physical_error_and_terminal_bytes=non_normal)
    total=sum(holds.values())
    if total>TASK_BYTES:
        raise ValueError('FULL_MORNING_WRITER_RESERVATION_EXCEEDED')
    return dict(query_count=QUERIES,native_limit=60000,stop_native=2200,error_native=200,
        periodic_unique_bound=PERIODIC_VALUES,path_value_bound=PATH_VALUES,
        residual_metadata_per_query=QUERY_METADATA_BYTES,items=holds,total_bytes=total,
        task_cap_bytes=TASK_BYTES,global_cap_bytes=GLOBAL_BYTES,margin_bytes=TASK_BYTES-total,
        compression_credit_bytes=0)


def selected(context):
    if REMAINING_METHODS.get(context.SOURCE.name) == context.METHOD:
        _, core = context.frozen_core()
        return core.get('complete_record_capacity') is True and core.get('native_prediction_evidence') is True
    return context.SOURCE.name in CAPACITY_ROOTS and context.METHOD in ('PSF','PCBF')


def task_limit(method):
    return SCCR_TASK_BYTES if method=='SCCR' else TASK_BYTES


def remaining_bound(method):
    """Reuse the formal recorder limits; SCCR has no solver subprocess."""
    if method not in LANES:
        raise ValueError('REMAINING_METHOD_CAPACITY_REQUIRED')
    certificate = bound()
    if method == 'SCCR':
        certificate['items']['console_bytes'] = 0
        certificate['total_bytes'] = sum(certificate['items'].values())
    certificate['task_cap_bytes'] = task_limit(method)
    certificate['margin_bytes'] = certificate['task_cap_bytes']-certificate['total_bytes']
    return certificate


class ProductionBudget(GroupBudget):
    @property
    def peak(self):
        return self.charged_before_group+2*TASK_BYTES+TRANSPORT+ROOT_RESERVE

    def __post_init__(self):
        byte_count(self.charged_before_group)
        if self.peak>GLOBAL_BYTES:
            raise ValueError('MORNING_TOTAL_RESERVATION')

    def admit_lane(self, method, *, own_allocated, pending_and_held):
        if method not in ('PSF','PCBF'):
            raise ValueError('MORNING_FILTER_LANE')
        amount=byte_count(own_allocated)+byte_count(pending_and_held)
        if amount>TASK_BYTES:
            raise ValueError('MORNING_TASK_RESERVATION')
        return self.peak-TASK_BYTES+amount

    def report(self):
        return dict(cpu_by_method={m:LANES[m] for m in ('PSF','PCBF')},
            global_cap=GLOBAL_BYTES,charged_before_group=self.charged_before_group,
            each_task_cap=TASK_BYTES,total_task_reservation=2*TASK_BYTES,
            one_serial_transport_reserve=TRANSPORT,root_reserve=ROOT_RESERVE,
            joint_peak=self.peak,margin=GLOBAL_BYTES-self.peak,model_admission=False)


class RemainingProductionBudget:
    """One SCCR or PRIEST assignment at a time, with no compression credit."""

    def __init__(self, charged_before_group, method):
        if method not in LANES:
            raise ValueError('REMAINING_PRODUCTION_ONE_LANE_REQUIRED')
        self.method = method
        self.charged_before_group = byte_count(charged_before_group)
        self.task_cap = task_limit(method)
        self.peak = self.charged_before_group + self.task_cap + TRANSPORT + ROOT_RESERVE
        if self.peak > GLOBAL_BYTES:
            raise ValueError('REMAINING_PRODUCTION_TOTAL_RESERVATION')

    def admit_lane(self, method, *, own_allocated, pending_and_held):
        if method != self.method:
            raise ValueError('REMAINING_PRODUCTION_WRONG_METHOD')
        used = byte_count(own_allocated)+byte_count(pending_and_held)
        if used > self.task_cap:
            raise ValueError('REMAINING_PRODUCTION_TASK_RESERVATION')
        return self.peak-self.task_cap+used

    def report(self):
        return dict(cpu_by_method={self.method:LANES[self.method]}, global_cap=GLOBAL_BYTES,
                    charged_before_group=self.charged_before_group, each_task_cap=self.task_cap,
                    total_task_reservation=self.task_cap, one_serial_transport_reserve=TRANSPORT,
                    root_reserve=ROOT_RESERVE, joint_peak=self.peak,
                    margin=GLOBAL_BYTES-self.peak, model_admission=False)
