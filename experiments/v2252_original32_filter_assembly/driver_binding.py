"""Validate actual initial state interface before installing any native callback."""
from experiments.v2251_cold_recording_adoption.driver_binding import RecordingGate as PriorGate,plan

class RecordingGate(PriorGate):
    def attach_initial(self,np,initial,counted_native,phase):
        self.owner()
        try:
            model=self.vehicle.m
            expected=dict(qpos=(int(model.nq),),qvel=(int(model.nv),),ctrl=(int(model.nu),),
                          mocap_pos=(int(model.nmocap),3),mocap_quat=(int(model.nmocap),4),time=())
            assert set(initial)==set(expected)
            for key,shape in expected.items():
                value=np.asarray(initial[key])
                assert value.shape==shape and value.dtype==np.dtype('<f8')
                assert value.nbytes<=8192,'EXCEPTION_STATE_FIELD_CAP_BEFORE_FIRST_NATIVE'
            return super().attach_initial(np,initial,counted_native,phase)
        except BaseException:
            self.sealed=True
            self.vehicle.native=self.blocked
            self.vehicle.step=self.blocked
            raise
