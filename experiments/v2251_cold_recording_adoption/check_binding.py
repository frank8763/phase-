"""Control fixtures only: no original Vehicle, factory or numerical imports."""
import ast
import hashlib
import json
import os
import signal
import sys
import time
from pathlib import Path
from types import SimpleNamespace
R = Path(__file__).resolve().parents[2]
S = R / 'runs/v2152_weekend_research_program'
C = Path(__file__).resolve().parent
FIX = S / 'V2251_CONTROL_LAYOUT'
sys.path.insert(0, str(R))
from experiments.v2251_cold_recording_adoption.driver_binding import RecordingGate, plan, KEY, FIELDS


class QuotaFixture:
    def __init__(self):
        self.output = FIX.resolve()
        self.grant = None
        self.holds = {}
        self.hold_calls = self.release_calls = 0
    def hold(self, key, value):
        assert key not in self.holds
        self.holds[key] = value
        self.hold_calls += 1
    def retire_grant(self): self.grant = None
    def release(self, key):
        del self.holds[key]
        self.release_calls += 1
    def charge_write(self, *args): raise RuntimeError('UNIT_NO_ORDINARY_IO')


class ArrayFixture:
    shape = (1,)
    def copy(self): return ArrayFixture()


class VehicleFixture:
    def __init__(self):
        self.out = FIX / 'physics'
        self.m = SimpleNamespace(ngeom=2, nflex=0, npair=0, nplugin=0, geom_type=[0, 6])
        self.d = SimpleNamespace(**{key: ArrayFixture() for key in FIELDS if key != 'time'}, time=0., ncon=0, contact=[])
        self.count = 0
        self.rows = []
        self.contacts = []
        self.calls = 0
        self.catalog = SimpleNamespace(audit=lambda: dict(root_body_id=1, robot_body_ids=[1], geoms=[dict(geom_id=0, category='support'), dict(geom_id=1, category='robot')]))
    def native(self, model, data):
        self.calls += 1
        data.time += .01
    def step(self, *args):
        self.native(self.m, self.d)
        self.count += 1
        self.contacts.append([])
        self.rows.append(dict(unit=True))


def main():
    assert os.sched_getaffinity(0) == {0}
    signal.alarm(120)
    output = S / 'COLD_RECORDING_ADOPTION.json'
    assert not output.exists() and (FIX / 'physics').is_dir()
    original = R / 'experiments/v2249_active_exception_context/driver.py'
    old = ast.parse(original.read_bytes())
    new = ast.parse((C / 'driver.py').read_bytes())
    assert isinstance(new.body[1], ast.Raise)
    edits = []
    class Restore(ast.NodeTransformer):
        def visit_ImportFrom(self, node):
            if node.module == 'experiments.v2251_cold_recording_adoption.driver_binding':
                node.module = 'experiments.v2235_guarded_driver_integration.driver_binding'
                node.names = [ast.alias(name='RecordingGate')]
                edits.append('import')
            return node
        def visit_Call(self, node):
            node = self.generic_visit(node)
            if isinstance(node.func, ast.Name) and node.func.id == 'RecordingGate':
                assert [key.arg for key in node.keywords] == ['plan']
                node.keywords = []
                edits.append('plan')
            return node
    assert ast.dump(Restore().visit(new), include_attributes=False) == ast.dump(old, include_attributes=False)
    assert sorted(edits) == ['import', 'plan']
    q = QuotaFixture()
    p = plan(53, catalog_upper=1048576, error_text_upper=1048576)
    gate = RecordingGate(q, FIX, plan=p)
    vehicle = VehicleFixture()
    gate.capture_vehicle(vehicle)
    try: vehicle.step(.1, 0.)
    except RuntimeError: pass
    else: raise AssertionError('BOOTSTRAP_STEP_UNBLOCKED')
    assert vehicle.calls == 0
    q.grant = {'initializer_unit': True}
    initial = {key: ArrayFixture() for key in FIELDS if key != 'time'}
    initial['time'] = 0.
    def counted(model, data): return gate.original_native(model, data)
    gate.attach_initial(None, initial, counted, lambda: 'normal')
    assert q.hold_calls == 1 and q.release_calls == 0 and q.holds[KEY] == p.reservation
    assert gate.sink.original_failed_path == (FIX / 'physics/FAILED_NATIVE_STATE.npz').resolve()
    assert gate.sink.output != gate.output
    gate.before_actual()
    vehicle.step(.1, 0.)
    assert vehicle.calls == 1 and vehicle.count == 1 and len(vehicle.rows) == 1
    assert gate.recorder.active is None
    gate.seal_actual()
    assert q.release_calls == 1 and not q.holds
    try: vehicle.native(vehicle.m, vehicle.d)
    except RuntimeError: pass
    else: raise AssertionError('SEALED_ACTUAL_NATIVE_UNBLOCKED')
    gate.allow_original_replay(counted, 1)
    try: vehicle.native(vehicle.m, vehicle.d)
    except AssertionError: pass
    else: raise AssertionError('REPLAY_STEPPED_ACTUAL_DATA')
    fresh = SimpleNamespace(time=0.)
    vehicle.native(vehicle.m, fresh)
    assert fresh.time == .01 and vehicle.d.time == .01
    directories = []
    for path in [FIX, FIX / 'physics']:
        assert not list(path.iterdir()) if path.name == 'physics' else list(path.iterdir()) == [FIX / 'physics']
        st = path.stat()
        directories.append(dict(path=str(path.relative_to(R)), device=st.st_dev, inode=st.st_ino))
    result = dict(checks_passed=True, scope='COHERENT_COLD_TOKEN_ADOPTION_NESTED_PHYSICS_PATH_DORMANT_SOURCE_AND_UNIT_ONLY',
                  whole_driver_AST_exact_after_two_declared_changes=True, driver_DENY_retained=True,
                  one_hold_zero_reholds_before_attach=True, one_release_only_after_seal=True,
                  actual_recorder_class_attached_to_explicit_unit_vehicle=True,
                  original_failed_NPZ_path_bound_to_vehicle_physics=True,
                  catalog_frozen_and_encoded_size_checked_before_attach_completion=True,
                  single_unit_step_and_separate_data_replay_callback_checked=True,
                  quota_vehicle_and_arrays_are_UNIT_fixtures=True, original_Source_model_NLP_native_replay_audit_calls=0,
                  source_error_model_and_normal_capture_full_capacity_qualified=False, physical_authorized=False,
                  formal_remaining=48, new_global_credit=0, empty_fixture_directories=directories,
                  source_SHA256={str(v.relative_to(R)): hashlib.sha256(v.read_bytes()).hexdigest() for v in C.iterdir() if v.suffix in ('.py', '.md')},
                  input_SHA256={str(original.relative_to(R)): hashlib.sha256(original.read_bytes()).hexdigest()}, created_unix=time.time())
    data = json.dumps(result, separators=(',', ':')).encode() + b'\n'
    assert len(data) <= 4096
    with output.open('xb') as stream: stream.write(data)
    print(json.dumps(dict(passed=True, original_models=0, original_native=0, hold_calls=q.hold_calls, releases=q.release_calls, nested_physics_path=True)))


if __name__ == '__main__': main()
