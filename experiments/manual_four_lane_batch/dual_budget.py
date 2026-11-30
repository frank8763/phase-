"""Reserve only PSF and PCBF for the fresh two-filter qualification."""

from experiments.v2333_manual_four_cpu.budget import (
    GLOBAL, LANES, ROOT_RESERVE, TASK, TRANSPORT, GroupBudget, byte_count,
)

FILTERS = ('PSF', 'PCBF')


class DualFilterBudget(GroupBudget):
    @property
    def peak(self):
        return self.charged_before_group + 2*TASK + TRANSPORT + ROOT_RESERVE

    def admit_lane(self, method, *, own_allocated, pending_and_held):
        if method not in FILTERS:
            raise ValueError('UNREGISTERED_DUAL_FILTER_LANE')
        used = byte_count(own_allocated) + byte_count(pending_and_held)
        if used > TASK:
            raise ValueError('LANE_224_MIB_EXCEEDED')
        return self.peak - TASK + used

    def report(self):
        return dict(cpu_by_method={m:LANES[m] for m in FILTERS}, global_cap=GLOBAL,
                    charged_before_group=self.charged_before_group,
                    each_task_cap=TASK, total_task_reservation=2*TASK,
                    one_serial_transport_reserve=TRANSPORT, root_reserve=ROOT_RESERVE,
                    joint_peak=self.peak, margin=GLOBAL-self.peak, model_admission=False)
