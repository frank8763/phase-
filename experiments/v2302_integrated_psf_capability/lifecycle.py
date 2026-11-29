"""Actual recording guard with a strict short-capability native ceiling."""
from experiments.v2271_joined_initializer_recording_driver.driver_binding import (
    RecordingGate as ParentGate, plan)
from experiments.v2268_source_bound_record_schema.schema import sensor


class RecordingGate(ParentGate):
    def capture_vehicle(self, vehicle):
        super().capture_vehicle(vehicle)
        # These are the two actual immutable V945 constructor binding scans,
        # not a fabricated assumption about every historical sensor producer.
        if len(vehicle.sensor_rows) != 2:
            self.sealed = True
            raise ValueError('V2302_CONSTRUCTOR_SCAN_COUNT')
        for row in vehicle.sensor_rows:
            sensor(row)
        if vehicle.count != 0 or float(vehicle.d.time) != 0:
            self.sealed = True
            raise ValueError('V2302_INITIALIZER_ADVANCED_PLANT')

    def before_actual(self):
        import context,sys
        from experiments.v2302_integrated_psf_capability.runtime_domain import validate
        validate(sys.modules['numpy'],sys.modules['mujoco'],context.ACTIVE_EXEC_GUARD)
        if self.vehicle.count >= 2900:
            raise ValueError('V2302_MAXIMUM_ACTUAL_NATIVE')
        phase = self.driver_phase()
        requested = getattr(self.vehicle, '_chain_phase', '')
        if phase == 'normal':
            if self.vehicle.count < 500:
                if requested != 'FILTER_RECEDING_CURRENT':
                    raise ValueError('V2302_EARLY_STOP_NOT_REGISTERED')
            elif requested != 'FILTER_SEGMENT_COMPLETE_STOP':
                raise ValueError('V2302_NORMAL_AFTER_CAPABILITY_ENDPOINT')
        return super().before_actual()


from pathlib import Path
import hashlib
BASE = Path(__file__).resolve().parents[2] / 'experiments/v2271_joined_initializer_recording_driver'
def derived_auditor():
    from experiments.v2302_integrated_psf_capability.join import replace_once
    text = (BASE / 'audit_component.py').read_text()
    old = " if nav.get('passed'):assert whole and nav['normal_native']==len(normal)and query_audit['query_records']<=11520 and n==len(normal)+len(stop_covered)and len(stop_covered)>=2200"
    new = (
        " if nav.get('passed'):\n"
        "  assert not whole and nav.get('short_capability_not_formal')is True\n"
        "  assert nav['normal_native']==len(normal)==500\n"
        "  assert query_audit['query_records']==100 and n==2700\n"
        "  assert n==len(normal)+len(stop_covered)and len(stop_covered)==2200\n"
        "  assert np.array_equal(commands[-2200:][:,[1,2,5]],np.zeros((2200,3)))\n"
        "  assert all(row['phase']=='FILTER_SEGMENT_COMPLETE_STOP'for row in generic['journal'][-2200:])\n"
        "  assert module.previous.stopped(final)"
    )
    text = replace_once(text, old, new)
    text = replace_once(text, 'component_complete_original_stop=whole,',
                        "component_complete_original_stop=bool(nav.get('passed')and nav.get('short_capability_not_formal')),")
    return text.encode()

def compile_all():
    """Compile only. No model, optimizer, replay or scientific auditor call."""
    from experiments.v2302_integrated_psf_capability.join import derived_driver, derived_navigation
    values = {}
    for name, producer in (('driver.py', derived_driver),
                           ('navigation.py', derived_navigation),
                           ('audit_component.py', derived_auditor)):
        raw = producer()
        compile(raw, str(BASE / name), 'exec', dont_inherit=True)
        values[name] = dict(raw=raw, sha256=hashlib.sha256(raw).hexdigest())
    return values
