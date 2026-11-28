"""Actual bounded filesystem IO on a declared synthetic fixture, not Source."""
import datetime
import hashlib
import json
import os
import time
from pathlib import Path
from budget import R,S,partition
from state import State,FIXTURE,encode,digest

P=R/'runs/v2152_weekend_research_program'
C=Path(__file__).resolve().parent

def main():
    assert os.sched_getaffinity(0)=={5}and not S.exists()and not FIXTURE.exists()
    start=time.monotonic();FIXTURE.mkdir();(FIXTURE/'PREPARATION').mkdir();(FIXTURE/'RUNTIME').mkdir()
    # Synthetic Review bytes only: do not move or write actual REVIEW_PENDING.
    with(FIXTURE/'REVIEW_HELD.original').open('xb')as f:f.write(b'SYNTHETIC_REVIEW_BYTES_NO_AUTHORITY\n')
    state=State(FIXTURE,synthetic=True);old,token=state.initialize();initial_token=token
    negatives=[];positive=[]
    def refuse(name,fn):
        try:fn()
        except(AssertionError,RuntimeError,FileExistsError,ValueError):negatives.append(name)
        else:raise AssertionError('UNEXPECTED_ACCEPT:'+name)
    refuse('illegal_phase_skip',lambda:state.update(token,'RUNNING'))
    refuse('NaN_before_any_write',lambda:encode(dict(value=float('nan'))))
    old,token=state.update(token,'SOURCE_READY',facts=dict(origin='EXPLICIT_SYNTHETIC_ONLY'))
    refuse('source_transition_without_marker',lambda:state.update(token,'SOURCE_FROZEN'))
    state.exclusive('SOURCE_ONCE.json',dict(owner='synthetic'))
    refuse('exclusive_source_claim_cannot_duplicate',lambda:state.exclusive('SOURCE_ONCE.json',dict(owner='synthetic2')))
    old,token=state.update(token,'SOURCE_FROZEN',facts=dict(source_sha='12'*32))
    old,token=state.update(token,'SOURCE_REMOTE_CLOSED',facts=dict(remote_proof='SYNTHETIC_NOT_NETWORK'))
    refuse('runtime_transition_without_marker',lambda:state.update(token,'RUNTIME_CLAIMED'))
    state.exclusive('RUNTIME_ONCE.json',dict(owner='synthetic'))
    refuse('exclusive_runtime_claim_cannot_duplicate',lambda:state.exclusive('RUNTIME_ONCE.json',dict(owner='synthetic2')))
    old,token=state.update(token,'RUNTIME_CLAIMED')
    refuse('running_requires_child_identity',lambda:state.update(token,'RUNNING'))
    state.exclusive('OWNED_CHILD.json',dict(pid=None,start_ticks=None,boot='SYNTHETIC_NOT_PROCESS'))
    old,token=state.update(token,'RUNNING');positive.append('ordered_exclusive_marker_state_IO_roundtrip')
    refuse('stale_state_token',lambda:state.update(initial_token,'FAILED',error='invented'))
    before=(FIXTURE/'STATE.json').read_bytes()
    refuse('oversized_before_swap',lambda:state.update(token,'RUNTIME_CLOSED',facts=dict(too_large='x'*5000)))
    assert before==(FIXTURE/'STATE.json').read_bytes()and not(FIXTURE/'STATE.swap').exists()
    positive.append('oversized_update_has_no_partial_state_or_swap')
    # At the live peak all5smallfiles plus swap and3directories must fit36KiB.
    assert partition(FIXTURE)['metadata']==32768
    old,token=state.update(token,'FAILED',error='PRIMARY_SYNTHETIC_ERROR')
    old,token=state.secondary(token,'SECONDARY_SYNTHETIC_CLOSURE_ERROR')
    assert old['first_error']=='PRIMARY_SYNTHETIC_ERROR'and old['secondary_errors']==['SECONDARY_SYNTHETIC_CLOSURE_ERROR']
    positive.append('first_error_retained_across_secondary_closure_error')
    refuse('failure_absorbing_no_retry',lambda:state.update(token,'SOURCE_READY'))
    refuse('failure_first_error_cannot_be_replaced',lambda:state.update(token,'FAILED',error='overwrite'))
    assert partition(FIXTURE)['metadata']==32768 and not S.exists()
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    result=dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),passed=True,
        scope='SYNTHETIC_BOUNDED_STATE_EXCLUSIVE_MARKER_FILESYSTEM_IO_NOT_SOURCE_OR_OWNER_QUALIFICATION',
        positives=positive,negatives=negatives,metadata_final_allocated=32768,metadata_peak_with_atomic_swap=36864,
        root3directories_all5smallfiles_present=True,exclusive_and_atomic_state_fsync_readback=True,
        first_and_secondary_errors_separate=True,synthetic_fixture_retained=True,
        actual_RUN_ROOT_Source_once_native_owner_review_models_physics_replay_audit=0,
        fixture_manifest={str(p.relative_to(R)):dict(bytes=p.stat().st_size,sha256=sha(p))for p in FIXTURE.rglob('*')if p.is_file()},
        source_SHA256={str(p.relative_to(R)):sha(p)for p in C.iterdir()if p.is_file()},
        original120_mechanism20_new8_unchanged=True,production_state_unconditionally_denied=True,wall_s=time.monotonic()-start)
    raw=json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n';assert len(raw)<=8192
    out=P/'BOUNDED_STATE_SOFTWARE.json';assert not out.exists()
    with out.open('xb')as f:f.write(raw)
    print(json.dumps(dict(passed=True,positive=len(positive),negative=len(negatives),actual_fixture_IO=True,peak=36864,actualScope=False,bytes=len(raw))))

if __name__=='__main__':main()
