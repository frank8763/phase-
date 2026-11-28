"""Place returned-frame validation INSIDE the existing all-exception recorder."""
from experiments.v2252_original32_filter_assembly.driver_binding import RecordingGate as PreviousGate,plan
from experiments.v2254_normal_support_capture.normal_contract import from_catalog,ReturnedStepContract

class RecordingGate(PreviousGate):
    def attach_initial(self,np,initial,counted_native,phase):
        self.owner()
        # No callbacks run here. The captured catalog is frozen before the first
        # admitted step. Every new assertion fault is itself inside the existing
        # complete exception observer, preserving an appended row/frame gap.
        envelope=from_catalog(self.vehicle.m,self.vehicle.catalog.audit())
        guard=ReturnedStepContract(self.vehicle,envelope)
        original=self.original_step
        def checked_step(*args,**kwargs):
            before=len(self.vehicle.rows)
            result=original(*args,**kwargs)
            guard.verify(before)
            return result
        self.original_step=checked_step
        self.normal_support_envelope=envelope
        return super().attach_initial(np,initial,counted_native,phase)
