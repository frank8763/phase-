"""Candidate packed capture with the original callbacks and stop lifecycle."""

from pathlib import Path

from experiments.manual_four_lane import record_block_close as packed
from experiments.manual_four_lane.lifecycle import RecordingGate as OriginalGate
from experiments.manual_four_lane.record_block_access import RecordAccess
from experiments.manual_four_lane.record_failure_sink import PackedFailureSink, packed_plan
from experiments.v2251_cold_recording_adoption.driver_binding import RecordingGate as ColdGate
from experiments.v2254_normal_support_capture.normal_contract import Envelope
from experiments.v2255_combined_prefix_reservation.combined import CombinedPrefixReservation
from experiments.v2269_scan_frontier_join.frontier import ScanFrontier


class FullPackedHold(CombinedPrefixReservation):
    def _required(self,rows,pending,remaining):
        if not 0<=rows<=60000 or not 0<=remaining<=60000-rows or pending not in (0,262144):
            raise ValueError('PACKED_PHYSICAL_ORIGINAL_CLOSURE_RANGE')
        return packed.allocation(packed.stream_bound())

    def _reserve(self,amount):
        if packed.KEY not in self.quota.holds:
            packed.reserve(self.quota)
        if self.quota.holds.get(packed.KEY)!=amount:
            raise ValueError('PACKED_PHYSICAL_PREHELD_CLOSURE_CHANGED')


class PackedCapture:
    def __init__(self,quota,np,initial,controller):
        self.quota = quota
        self.np = np
        self.initial = initial
        self.controller = controller
        self.secondary_close_errors = []
        self.finish_attempted = False
        self.canonical_complete = False
        self.access = None

    def update(self,vehicle,*,requested_native=0):
        # The fixed full-case hold already includes all rows and scan emissions.
        if len(vehicle.rows)+requested_native>60000 or len(vehicle.sensor_rows)>12003:
            raise ValueError('PACKED_PHYSICAL_RECORD_LIMIT')
        return 0

    def finish_all(self,vehicle):
        if self.finish_attempted or self.controller.mode!='sealed' or self.quota.grant is not None:
            raise ValueError('PACKED_PHYSICAL_SINGLE_QUIESCENT_FINISH')
        self.finish_attempted = True
        receipt = packed.save(self.quota,vehicle,self.np,self.initial,actual_sealed=True,
                              canonical_gap=self.controller.canonical_gap)
        self.canonical_complete = receipt['canonical_complete']
        self.controller.capture_saved = True
        self.controller.Nplus1_saved = self.canonical_complete
        self.controller.closed = True
        self.controller.mode = 'saved' if self.canonical_complete else 'saved_available_prefix'
        if self.canonical_complete:
            import context
            out = self.quota.output
            self.access = RecordAccess(out,out/'PHYSICAL_RECORDS.blocks',receipt,self.np,real_json=context.read)
        np = self.np
        return dict(actual_native=vehicle.count,fully_recorded_native=len(vehicle.rows),
                    minimum_actual_clearance_m=vehicle.min_clear,minimum_self_margin_m=vehicle.min_self,
                    bad_contacts=vehicle.bad,final_body=vehicle.body(),
                    final_translation_speed_m_s=float(np.linalg.norm(vehicle.d.qvel[:2])),
                    root_guard_native_count=vehicle.audit.native_count,
                    goal_distance_m=float(np.linalg.norm(vehicle.d.qpos[:2]-vehicle.case['goal_xy'])),
                    first_actor_detection=vehicle.first_detection,actual_travel_after_detection_m=vehicle.discovered_travel,
                    packed_physical=receipt,canonical_Nplus1_omitted_due_gap_or_unknown=not self.canonical_complete)


class PackedGate(OriginalGate):
    def __init__(self,quota,output,*,plan,close_deadline):
        if plan!=packed_plan():
            raise ValueError('PACKED_PHYSICAL_EXACT_FAILURE_PLAN_REQUIRED')
        ColdGate.__init__(self,quota,output,plan=plan)
        self.combined = FullPackedHold(quota,Envelope(53,(),(),69,480,464))
        self.capture = None
        self.stop_verified = False
        self.close_deadline = close_deadline

    def create_capture(self,np,initial):
        if self.capture is not None or self.vehicle.count!=0:
            raise ValueError('PACKED_PHYSICAL_ADOPT_ACTUAL_CONSTRUCTOR_ONCE')
        self.scan_frontier = ScanFrontier(self.vehicle)
        self.capture = PackedCapture(self.quota,np,initial,self.combined)
        self.combined.actual_pending = self.capture.update(self.vehicle)
        return self.capture

    def attach_initial(self,np,initial,counted_native,phase):
        super().attach_initial(np,initial,counted_native,phase)
        try:
            unused = self.sink
            if (unused.events or unused.active is not None or unused.poisoned
                    or self.recorder.active is not None or self.recorder.calls):
                raise ValueError('PACKED_FAILURE_SWITCH_ONLY_BEFORE_ANY_NATIVE')
            sink = PackedFailureSink(self.quota,output=self.physics_output,np=np,
                        expected_shapes={k:v.shape for k,v in initial.items()},plan=self.plan)
            sink.bind_active_record(lambda:self.recorder.active)
            self.sink = sink
            self.recorder.write = sink
        except BaseException:
            self.sealed = True
            self.recorder.poisoned = True
            self.vehicle.step = self.vehicle.native = self.blocked
            raise
