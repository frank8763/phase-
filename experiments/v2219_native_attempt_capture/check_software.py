"""One fixed fake failure matrix and original source ordering witness."""
import ast
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
from types import SimpleNamespace
from attempts import NativeAttempts

R = Path(__file__).resolve().parents[2]
OUT = R/'runs/v2152_weekend_research_program/NATIVE_ATTEMPT_CAPTURE_SOFTWARE.json'
PINS = {
    'experiments/v858_nav2_verified/vehicle.py': 'bc1d52585fef8fee8885ae0ec70ae5db9e6a128e41af84238a3b93492c853add',
    'experiments/v2180_fresh_projection_component/driver.py': 'acb8e7848a7d168c346e0198e1dd9689340c4106585d9810fd0fd5c16191a496',
    'experiments/v1439_actual_ros_startup_close/capture_budget.py': '9fb6b8f493a9978ecc6768ef551d7b82b6e4c60771fe8e7500cb2fa2efd1610c',
}


class FakeVehicle:
    def __init__(self, failure):
        self.failure = failure
        self.count = 0
        self.rows = []
        self.contacts = [[]]
        self.calls = 0
        self.marker = RuntimeError('FIXED_' + str(failure))
        self.d = SimpleNamespace(time=0., **{k: [0.] for k in ('qpos','qvel','ctrl','mocap_pos','mocap_quat')})

    def native(self):
        self.calls += 1
        self.d.time += .01
        self.d.qpos[0] += 1.
        if self.failure == 'inside_native':
            raise self.marker
        return 'NATIVE_RETURN'

    def step(self, v=0., w=0., stale=False):
        if self.failure == 'before_native':
            raise self.marker
        assert self.native() == 'NATIVE_RETURN'
        if self.failure == 'after_native_before_count':
            raise self.marker
        self.count += 1
        self.contacts.append([(1,2,'ground_support',-.001)])
        if self.failure == 'after_contact':
            raise self.marker
        self.rows.append(dict(qpos=self.d.qpos.copy()))
        if self.failure == 'after_record':
            raise self.marker
        return 'STEP_RETURN'


def execute():
    assert os.sched_getaffinity(0) == {0}
    assert not OUT.exists()
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('SOFTWARE120S')))
    signal.alarm(120)
    sources = {}
    for path, digest in PINS.items():
        raw = (R/path).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == digest
        sources[path] = ast.parse(raw)
    cls = next(n for n in sources[next(iter(PINS))].body if isinstance(n,ast.ClassDef) and n.name=='Vehicle')
    step = next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='step')
    # Exact original source lines, no compilation/import of the original class.
    native_line = next(n.lineno for n in ast.walk(step) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='native')
    check_line = next(n.lineno for n in ast.walk(step) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='check')
    append_line = next(n.lineno for n in ast.walk(step) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='append' and isinstance(n.func.value,ast.Attribute) and n.func.value.attr=='rows')
    assert native_line < check_line < append_line
    cases = []
    for failure in (None,'before_native','inside_native','after_native_before_count','after_contact','after_record'):
        vehicle = FakeVehicle(failure)
        observer = NativeAttempts(vehicle,max_attempts=2)
        error = None
        try:
            assert vehicle.step(.01,0.,False) == 'STEP_RETURN'
        except RuntimeError as caught:
            assert caught is vehicle.marker, 'PRIMARY_EXCEPTION_IDENTITY'
            error = caught
        assert (error is not None) == (failure is not None)
        assert vehicle.calls == (0 if failure == 'before_native' else 1), 'NO_EXTRA_NATIVE_CALL'
        rec = observer.records[0]
        assert rec['native_status'] == ('NOT_CALLED' if failure=='before_native' else 'INFLIGHT_UNKNOWN' if failure=='inside_native' else 'RETURNED')
        if failure == 'inside_native':
            assert rec['after_state']['qpos'] == [1.]
            for operation in (vehicle.step, observer.close):
                try: operation()
                except RuntimeError: pass
                else: raise AssertionError('UNKNOWN_MUST_BLOCK')
        else:
            expected = failure in ('after_native_before_count','after_contact')
            assert rec['requires_failed_step_fullstate_capture'] is expected
            if expected:
                assert rec['immediate_native_state']['qpos']==rec['after_state']['qpos']==[1.]
            vehicle.failure = None
            assert vehicle.step() == 'STEP_RETURN'
            assert rec['after_state']['qpos'] == ([0.] if failure=='before_native' else [1.]), 'SNAPSHOT_NOT_ALIASED'
            observer.close()
        cases.append(dict(failure=failure,summary=observer.summary(),original_exception_preserved=True))
    v=FakeVehicle(None)
    o=NativeAttempts(v,max_attempts=1)
    try: NativeAttempts(v,max_attempts=1)
    except RuntimeError: pass
    else: raise AssertionError('DUPLICATE_INSTALL')
    v.step()
    try: v.step()
    except RuntimeError: pass
    else: raise AssertionError('CAP_REFUSAL')
    assert v.calls==1
    o.close()
    return dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
                passed_software_only=True,scope='NEW_NATIVE_ATTEMPT_CAPTURE_IMPLEMENTATION_FIXED_SYNTHETIC_FAILURE_MATRIX',
                original_vehicle_source_order=dict(native=native_line,safety_check=check_line,canonical_row_append=append_line),
                original_failed_step_can_integrate_without_canonical_row=True,cases=cases,
                duplicate_install_and_before_native_cap_refusals=True,source_SHA256=PINS,
                helper_SHA256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(__file__).with_name('attempts.py')]},
                original_driver_not_yet_integrated=True,complete_future_contact_byte_bound_established=False,
                actual_writer_IO_original_vehicle_replay_independent_qualification=False,
                original_modules_Source_models_NN_render_physics_replay_audit_calls=0,
                original_common120_mechanism20_new8_unchanged=True,provenance='LATE_LOCAL_NOT_REMOTE_COVERED')


if __name__=='__main__':
    try: result=execute()
    except Exception as error: result=dict(passed_software_only=False,first_error=repr(error),no_retry=True)
    raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n'
    assert len(raw)<=8192
    with OUT.open('xb') as stream: stream.write(raw)
    print(raw.decode(),end='')
