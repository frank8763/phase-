"""Real applied RPP prefix, real unexecuted SCCR proposal; stdlib only."""
import copy,datetime,hashlib,importlib.util,json,os,signal,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(R))
from experiments.v2224_typed_virtual_history.history import CommittedVirtualHistory,RAW,EQUIVALENT,UNITS,digest
from experiments.v2223_common_union_producer.contract import validate_history
S=R/'runs/v2152_weekend_research_program'
P=R/'runs/v1978_rpp_first_common_round/actual'
Q=R/'runs/v2176_sccr_common_plant_component/components/SCCR/actual'
OUT=S/'TYPED_VIRTUAL_HISTORY_SAVED.json'
PINS={str(P/'APPLIED_JOURNAL.json'):'c76471a2c165c3f878fae81772b7f25f52504daa3fe35f824d3da0e262adba50',
      str(P/'cycle_0000_origin.json'):'148fd93bb04ab5b6231e5b9f723c4ddd0c3db60c32f869db029d96fd63b2d9be',
      str(P/'cycle_0001_origin.json'):'6ecef0c51f9ed4d779d8cb95e71f27aa94c3901dac79bb2dddb45d2215c686eb',
      str(Q/'SCCR_CP_000000_PROPOSAL.json'):'077b3838b02baccb30674ff3aea410da35853bb583606e5ee2e6fc1ecf353b6e'}

def execute():
    assert os.sched_getaffinity(0)=={0}and not OUT.exists()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('HISTORY60S')));signal.alarm(60)
    saved={}
    for p,h in PINS.items():
        raw=Path(p).read_bytes();assert len(raw)<=2097152 and hashlib.sha256(raw).hexdigest()==h;saved[p]=json.loads(raw)
    origin=saved[str(P/'cycle_0000_origin.json')]['receipt'];end=saved[str(P/'cycle_0001_origin.json')]['receipt']
    rows=saved[str(P/'APPLIED_JOURNAL.json')][:5];assert all(r['request']==[.1,0.,False]for r in rows)
    episode='SAVED_RPP_V1978_NOT_NEW_NATIVE_SCCR'
    def prepared():
        h=CommittedVirtualHistory(episode_id=episode,origin_receipt=origin,convention=EQUIVALENT)
        token=h.propose(origin_receipt=origin,body_request=[.1,0.,False]);return h,dict(token=token,applied_rows=copy.deepcopy(rows),end_receipt=copy.deepcopy(end))
    h,p=prepared();value=h.commit(**p)
    assert value['virtual_action']==[0.,.1/.12]and value['units']==UNITS
    assert value['commit']['history_convention']==EQUIVALENT and not value['commit']['native_SCCR_action_reconstructed']
    common=[dict(episode_id=episode,before_native=r['before_native'],request=r['request'],applied=r['applied'])for r in rows]
    validate_history(value,episode_id=episode,native=5,applied_rows=common)
    assert value['commit']['full_applied_journal_sha256']==digest(rows)
    negatives=[]
    for name,mutate in [('missing_row',lambda p:p['applied_rows'].pop()),('unapplied',lambda p:p['applied_rows'][1].update(applied=False)),('different_request',lambda p:p['applied_rows'][1]['request'].__setitem__(0,.09)),('wrong_order',lambda p:p['applied_rows'][1].update(before_native=4)),('wrong_token',lambda p:p.update(token='0'*64)),('borrowed_end',lambda p:p['end_receipt'].update(packet_sha256='0'*64))]:
        h,p=prepared();mutate(p)
        try:h.commit(**p)
        except (AssertionError,KeyError,ValueError,TypeError):assert h.poisoned;negatives.append(name)
        else:raise AssertionError(name)
    h,p=prepared()
    try:h.previous_action()
    except AssertionError:negatives.append('pending_is_not_history')
    else:raise AssertionError('UNCOMMITTED_HISTORY')
    for name,req,raw in [('mixed_meanings',[.1,0.,False],[0.,35.04]),('below_deadband',[.001,0.,False],None),('zero_speed_yaw',[0.,.001,False],None)]:
        h=CommittedVirtualHistory(episode_id=episode,origin_receipt=origin,convention=EQUIVALENT)
        try:h.propose(origin_receipt=origin,body_request=req,raw_virtual=raw)
        except AssertionError:assert h.poisoned;negatives.append(name)
        else:raise AssertionError(name)
    # Saved SCCR proposal was refused before normal execution. Its actual first
    # five rows are error-stop zeros, so never manufacture a committed raw action.
    proposal=saved[str(Q/'SCCR_CP_000000_PROPOSAL.json')]
    raw=(Q/'APPLIED_JOURNAL.json').read_bytes();assert len(raw)<=2097152
    qrows=json.loads(raw)[:5];assert all(row['request']==[0.,0.,False]for row in qrows)
    rawrecord=(Q/'SCCR_UNION_000000.json').read_bytes();assert hashlib.sha256(rawrecord).hexdigest()=='db299c20249740bd0f6378f20936de0c88945b5af15a58262df5daa3a4ab2601'
    qo=json.loads(rawrecord)['receipt'];se=proposal['episode_id']
    h=CommittedVirtualHistory(episode_id=se,origin_receipt=qo,convention=RAW)
    token=h.propose(origin_receipt=qo,body_request=proposal['request'],raw_virtual=proposal['virtual'])
    # V2176 has no accepted normal endreceipt. Do not borrow RPP's receipt to
    # pretend raw history committed; compare actual recorded requests directly.
    assert any(r['request']!=proposal['request']for r in qrows)
    assert h.previous==[0.,0.]and h.commit_record is None and h.pending is not None
    negatives.append('saved_SCCR_refused_proposal_not_actual_error_stop_history')
    pins={str(Path(p).relative_to(R)):h for p,h in PINS.items()}
    pins[str((Q/'APPLIED_JOURNAL.json').relative_to(R))]=hashlib.sha256(raw).hexdigest()
    pins[str((Q/'SCCR_UNION_000000.json').relative_to(R))]=hashlib.sha256(rawrecord).hexdigest()
    return dict(scope='TYPED_HISTORY_NEW_IMPLEMENTATION_REAL_SAVED_PREFIX_NOT_PHYSICAL_QUALIFICATION',created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),saved_data_checks_passed=True,real_applied_RPP_rows=5,real_RPP_receipts=2,typed_history_value=value,fixed_negatives=negatives,real_SCCR_proposal_not_committed=True,positive_raw_SCCR_commit_executed=False,common_producer_history_schema_compatible=True,live_producer_driver_source_authenticity_or_native_equivalence_proven=False,original_Source_model_NN_render_FFI_physics_replay_audit=0,common120_mechanism20_new8_unchanged=True,source_input_sha256=pins,new_helper_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in [Path(__file__),Path(__file__).with_name('history.py')]})

if __name__=='__main__':
    try:result=execute()
    except BaseException as e:result=dict(saved_data_checks_passed=False,first_error=repr(e),no_blind_retry=True)
    raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n';assert len(raw)<=4096
    with OUT.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:result[k]for k in ['saved_data_checks_passed','first_error','real_applied_RPP_rows']if k in result}))
