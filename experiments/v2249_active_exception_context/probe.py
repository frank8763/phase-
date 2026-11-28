"""Pure Python exception semantics, software callbacks only, zero simulation."""
import hashlib,json,os,signal,sys
from pathlib import Path
C=Path(__file__).resolve().parent;sys.path.insert(0,str(C))
from exception_context import require_clear_exception_context,ActiveExceptionContext
assert os.sched_getaffinity(0)=={0};signal.alarm(90)
assert not any(n in sys.modules for n in ['numpy','scipy','mujoco','torch','jax'])
calls=[]
def callback():require_clear_exception_context();calls.append('SOFTWARE_ONLY')
callback();assert len(calls)==1
huge='SYNTHETIC_PEER_TEXT:'+'X'*(1048576+128)
handled=ValueError(huge);stored=None
try:
    raise handled
except BaseException as error:
    stored=repr(error)
finally:
    # Exact relevant original-driver control flow: except completes, then finally.
    assert sys.exc_info()[0]is None
    for _ in range(200):callback()
assert len(calls)==201 and len(stored)>1048576
blocked=0;before=len(calls)
try:
    raise handled
except BaseException as error:
    try:callback()
    except ActiveExceptionContext as stopped:
        assert stopped.__context__ is error;blocked+=1
    else:raise AssertionError('ACTIVE_HANDLED_CONTEXT_ENTERED_CALLBACK')
assert len(calls)==before
pending=ValueError(huge)
try:
    try:raise pending
    finally:
        try:callback()
        except ActiveExceptionContext as stopped:
            assert stopped.__context__ is pending;blocked+=1
        else:raise AssertionError('ACTIVE_UNHANDLED_FINALLY_ENTERED_CALLBACK')
except ValueError as error:assert error is pending
assert len(calls)==before
def fresh_step_fault():
    require_clear_exception_context();raise KeyError('SYNTHETIC_FRESH_STEP_FAULT')
try:fresh_step_fault()
except KeyError as error:assert error.__context__ is None
else:raise AssertionError('FRESH_STEP_FAULT_MISSING')
print(json.dumps(dict(passed=True,python=sys.version,software_callbacks=len(calls),ordinary_caught_error_finally_callbacks=200,active_context_negatives=blocked,synthetic_outer_repr_bytes=len(stored.encode()),synthetic_outer_repr_sha256=hashlib.sha256(stored.encode()).hexdigest(),fresh_step_fault_has_no_external_context=True,models_native_Controller_NLP_replay_audit_calls=0,source_string_upper_or_physical_qualified=False)))
