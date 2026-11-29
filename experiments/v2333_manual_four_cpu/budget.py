"""Four fixed reservations under the human-authorized 16 GiB limit.

This is a capacity calculation, not a source, writer or model qualification.
The group owner must hold both original locks for the entire group lifetime.
Each isolated worker may write only its own 224 MiB output; transport is serial.
"""
from dataclasses import dataclass

MIB = 1024**2
GLOBAL = 16 * 1024**3
TASK = 224 * MIB
TRANSPORT = 272 * MIB
ROOT_RESERVE = 512 * MIB
LANES = {"PSF": 0, "PCBF": 1, "SCCR": 2, "PRIEST": 3}


def byte_count(value):
    if type(value) is not int or value < 0:
        raise ValueError("NONNEGATIVE_INTEGER_BYTES_REQUIRED")
    return value


@dataclass(frozen=True)
class GroupBudget:
    charged_before_group: int

    def __post_init__(self):
        byte_count(self.charged_before_group)
        if self.peak > GLOBAL:
            raise ValueError("FOUR_LANE_RESERVATION_EXCEEDS_16_GIB")

    @property
    def peak(self):
        return self.charged_before_group + len(LANES) * TASK + TRANSPORT + ROOT_RESERVE

    def admit_lane(self, method, *, own_allocated, pending_and_held):
        if method not in LANES:
            raise ValueError("UNREGISTERED_METHOD")
        own = byte_count(own_allocated)
        needed = byte_count(pending_and_held)
        if own + needed > TASK:
            raise ValueError("LANE_224_MIB_EXCEEDED")
        # Other workers retain their complete slices, even when still empty.
        # Do not return speculative compression/deletion credit to another lane.
        simultaneous_upper = (self.charged_before_group + 3 * TASK + own
                              + needed + TRANSPORT + ROOT_RESERVE)
        if simultaneous_upper > GLOBAL:
            raise ValueError("JOINT_16_GIB_EXCEEDED")
        return simultaneous_upper

    def report(self):
        return dict(cpu_by_method=dict(LANES), global_cap=GLOBAL,
                    charged_before_group=self.charged_before_group,
                    each_task_cap=TASK, total_task_reservation=4 * TASK,
                    one_serial_transport_reserve=TRANSPORT,
                    root_reserve=ROOT_RESERVE, joint_peak=self.peak,
                    margin=GLOBAL-self.peak, model_admission=False)
