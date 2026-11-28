"""Source-exposed exception routes; no original imports or executions."""
import ast,datetime,hashlib,json,os,signal
from pathlib import Path

R=Path(__file__).resolve().parents[2]
S=R/'runs/v2152_weekend_research_program'
OUT=S/'FAILED_NATIVE_SOURCE_COVERAGE.json'

def readout():
    assert os.sched_getaffinity(0)=={0} and not OUT.exists()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('SOURCE60S')))
    signal.alarm(60)
    vehicle=R/'experiments/v858_nav2_verified/vehicle.py'
    driver=R/'experiments/v2228_original_driver_failure_hooks/driver.py'
    hooks=driver.with_name('hooks.py')
    text=vehicle.read_text();tree=ast.parse(text)
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef)and n.name=='Vehicle')
    step=next(n for n in cls.body if isinstance(n,ast.FunctionDef)and n.name=='step')
    native_calls=[n for n in ast.walk(step)if isinstance(n,ast.Call)and ast.unparse(n.func)=='self.native']
    assert len(native_calls)==1
    native=native_calls[0]
    guards=[n for n in ast.walk(step)if isinstance(n,ast.Try)]
    assert len(guards)==1
    guard=guards[0]
    assert len(guard.body)==1 and 'self.check()'in ast.unparse(guard.body[0])
    assert len(guard.handlers)==1 and ast.unparse(guard.handlers[0].type)=='BaseException'
    writes=[n for n in ast.walk(guard.handlers[0])if isinstance(n,ast.Call)and ast.unparse(n.func)=='np.savez_compressed']
    assert len(writes)==1 and 'FAILED_NATIVE_STATE.npz'in ast.unparse(writes[0])
    assert isinstance(guard.handlers[0].body[-1],ast.Raise)
    rows=[]
    # Top-level statements and nested actor branches outside the protected try.
    for statement in step.body:
        if statement is guard:continue
        if (statement.lineno,statement.col_offset)<(native.lineno,native.col_offset):continue
        rows.append(dict(lines=[statement.lineno,statement.end_lineno],source=ast.get_source_segment(text,statement)))
    expected=['self.audit.after_native','self.actor.synchronize','self.discovered_travel','self.previous_xy','NATIVE_CTRL_MUTATION','self.commands.append','self.rows.append']
    outside='\n'.join(row['source']for row in rows)
    assert all(x in outside for x in expected)
    # Same-line statements include self.native and count increment. The report
    # labels this source region, not every node as necessarily post-return.
    assert len(rows)==9,('SOURCE_SHAPE_CHANGED',len(rows))
    ht=hooks.read_text();dt=driver.read_text()
    assert "if v.count==before_native:return"in ht
    assert "ORIGINAL_FAILURE_FILE_MISSING"in ht and "ORIGINAL_NATIVE_COMPLETION_UNKNOWN"in ht
    assert 'len(v.rows)==actual'in dt and 'V2228_DORMANT_SOURCE_ONLY_NO_RUNTIME_ADMISSION'in dt
    sources=[vehicle,driver,hooks,Path(__file__),Path(__file__).with_name('PROTOCOL.md')]
    return dict(scope='SOURCE_EXCEPTION_REACHABILITY_NOT_OBSERVED_FAULT_OR_RUNTIME_BRANCH_COVERAGE',created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),source_readout_complete=True,native_call_line=native.lineno,protected_check_try_lines=[guard.lineno,guard.end_lineno],original_failure_write_line=writes[0].lineno,unprotected_source_regions=rows,exposed_operation_families=expected,original_failed_npz_emitted_only_for_check_exception=True,failure_file_writer_can_itself_replace_check_exception=True,native_inflight_unknown_never_assumed_returned=True,V2228_no_count_increment_path_does_not_capture=True,V2228_missing_file_poisons_and_blocks_more_native=True,canonical_missing_row_not_fabricated=True,reserving_only_existing_FAILED_NATIVE_STATE_writer_is_complete=False,required_next='Pre-reserved driver-bound immediate full-state plus contact/attempt capture for EVERY original step exception; preserve original exception and known-vs-unknown native completion. Existing failed-NPZ retention is supplemental. Bind replay/auditor without fabricating original rows; then all-in capacity and new Source qualification.',source_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in sources},original_module_Source_model_NN_renderer_physics_replay_scientific_audit_calls=0,formal120_mechanism20_new8_unchanged=True,physical_authorized=False)

if __name__=='__main__':
    try:result=readout()
    except BaseException as error:result=dict(source_readout_complete=False,first_error=repr(error),no_blind_retry=True)
    raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n'
    assert len(raw)<=4096
    with OUT.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:result[k]for k in ['source_readout_complete','first_error']if k in result}))
