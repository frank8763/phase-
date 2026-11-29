"""Full-route recording guard with assigned-CPU native callback validation."""
import sys
from pathlib import Path
from experiments.v2271_joined_initializer_recording_driver.driver_binding import (
    RecordingGate as ParentGate,plan)
from experiments.v2268_source_bound_record_schema.schema import sensor

R=Path(__file__).resolve().parents[2]


def validate(np,mj,guard):
    import context
    if guard is not context.ACTIVE_EXEC_GUARD:
        raise ValueError('FOREIGN_LIVE_RECORDING_GUARD')
    runtime_path=R/'experiments/v2302_integrated_psf_capability/runtime_domain.py'
    callback_path=R/'experiments/v2302_integrated_psf_capability/native_callbacks.py'
    runtime=context.load('manual_actual_assigned_runtime_predicates',runtime_path)
    callback=context.load('manual_actual_assigned_native_callbacks',callback_path)
    alias='experiments.v2302_integrated_psf_capability.runtime_domain'
    package=sys.modules.get('experiments.v2302_integrated_psf_capability')
    if package is None:
        import experiments.v2302_integrated_psf_capability as package
    old=sys.modules.get(alias);old_attr=getattr(package,'runtime_domain',None)
    sys.modules[alias]=runtime;package.runtime_domain=runtime
    try:
        canonical=R/'runs/manual_overnight_source_scope/methods'/context.METHOD/'NATIVE_CALLBACK_ELF_BINDING.json'
        return callback.validate(np,mj,guard,canonical,
                                 context.GLOBAL_LOCK_FDS)
    finally:
        if old is None:sys.modules.pop(alias,None)
        else:sys.modules[alias]=old
        if old_attr is None:delattr(package,'runtime_domain')
        else:package.runtime_domain=old_attr


class RecordingGate(ParentGate):
    def capture_vehicle(self,vehicle):
        super().capture_vehicle(vehicle)
        if vehicle.count!=0 or float(vehicle.d.time)!=0 or len(vehicle.sensor_rows)!=2:
            self.sealed=True
            raise ValueError('ORIGINAL_ZERO_NATIVE_CONSTRUCTOR_SCAN_COUNT')
        for row in vehicle.sensor_rows:sensor(row)

    def before_actual(self):
        import context
        validate(sys.modules['numpy'],sys.modules['mujoco'],context.ACTIVE_EXEC_GUARD)
        if self.vehicle.count>=60000:
            raise ValueError('ORIGINAL_MAXIMUM_ACTUAL60000')
        return super().before_actual()
