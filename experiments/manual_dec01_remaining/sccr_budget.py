"""Reserve one 224 MiB lane under the existing sequential-round cap."""

from experiments.v2333_manual_four_cpu.budget import (
    GLOBAL, LANES, ROOT_RESERVE, TASK, TRANSPORT, GroupBudget, byte_count,
)


SCOPE = 'FRESH_ACTUAL_SINGLE_SCCR_QUALIFICATION_RESERVATION'


class SCCRQualificationBudget(GroupBudget):
    @property
    def peak(self):
        return self.charged_before_group + TASK + TRANSPORT + ROOT_RESERVE

    def admit_lane(self, method, *, own_allocated, pending_and_held):
        if method != 'SCCR':
            raise ValueError('SINGLE_QUALIFICATION_SCCR_ONLY')
        used = byte_count(own_allocated) + byte_count(pending_and_held)
        if used > TASK:
            raise ValueError('LANE_224_MIB_EXCEEDED')
        return self.peak - TASK + used

    def report(self):
        return dict(cpu_by_method={'SCCR': LANES['SCCR']}, global_cap=GLOBAL,
                    charged_before_group=self.charged_before_group,
                    each_task_cap=TASK, total_task_reservation=TASK,
                    one_serial_transport_reserve=TRANSPORT, root_reserve=ROOT_RESERVE,
                    joint_peak=self.peak, margin=GLOBAL-self.peak, model_admission=False)
