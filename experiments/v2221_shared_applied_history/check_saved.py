"""Saved real prefix positive; fixed corruptions never touch a plant."""
import copy
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
from history import AppliedHistory,digest

R=Path(__file__).resolve().parents[2]
S=R/'runs/v2152_weekend_research_program'
P=R/'runs/v1978_rpp_first_common_round/actual'
PINS={
 'APPLIED_JOURNAL.json':'c76471a2c165c3f878fae81772b7f25f52504daa3fe35f824d3da0e262adba50',
 'cycle_0000_origin.json':'148fd93bb04ab5b6231e5b9f723c4ddd0c3db60c32f869db029d96fd63b2d9be',
 'cycle_0001_origin.json':'6ecef0c51f9ed4d779d8cb95e71f27aa94c3901dac79bb2dddb45d2215c686eb',
 'RESULT.json':'4372cc5a61a2a635ca371f31a0fb89aefef878403802d0840ec30e1f898cf599',
}
OUT=S/'SHARED_APPLIED_HISTORY_SOFTWARE.json'


def execute():
 assert os.sched_getaffinity(0)=={0} and not OUT.exists()
 signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('HISTORY120S')))
 signal.alarm(120)
 saved={}
 for name,sha in PINS.items():
  raw=(P/name).read_bytes();assert len(raw)<=2097152 and hashlib.sha256(raw).hexdigest()==sha
  saved[name]=json.loads(raw)
 origin=saved['cycle_0000_origin.json']['receipt'];end=saved['cycle_0001_origin.json']['receipt']
 rows=saved['APPLIED_JOURNAL.json'][:5]
 assert all(row['request']==[.1,0.,False] for row in rows)
 closed=saved['RESULT.json'];assert closed['closed'] and not closed['passed'] and closed['replay']['passed'] and closed['independent_audit']['passed']
 episode='SAVED_V1978_FIRST_FIVE_NOT_NEW_NAVIGATION'
 def prepared():
  history=AppliedHistory(episode_id=episode,origin_receipt=origin)
  token=history.propose(episode_id=episode,origin_receipt=origin,requests=[row['request'] for row in rows])
  return history,dict(episode_id=episode,token=token,applied_rows=copy.deepcopy(rows),end_receipt=copy.deepcopy(end))
 history,params=prepared();value=history.commit(**params)
 assert value['applied_prefix_sha256']==digest(rows) and value['end_native']==5
 assert value['raw_virtual_steer_wheel_action']is None and not value['native_SCCR_previous_action_reconstructed']
 assert history.previous_body_prefix()==value
 negatives=[]
 mutations=[
  ('missing_row',lambda p:p['applied_rows'].pop()),
  ('unapplied_row',lambda p:p['applied_rows'][2].update(applied=False)),
  ('altered_request',lambda p:p['applied_rows'][2]['request'].__setitem__(0,.09)),
  ('wrong_order',lambda p:p['applied_rows'][2].update(before_native=3)),
  ('foreign_episode',lambda p:p.update(episode_id='OTHER')),
  ('foreign_token',lambda p:p.update(token='0'*64)),
  ('origin_memory',lambda p:p['applied_rows'][0]['last_ctrl'].__setitem__(0,.1)),
  ('receipt_hash',lambda p:p['end_receipt'].update(packet_sha256='0'*64)),
  ('end_clock',lambda p:p['end_receipt']['packet'].update(sim_time=.1)),
  ('wrong_end_native',lambda p:p['end_receipt']['packet'].update(native_tick=10)),
  ('stale_actual_request',lambda p:p['applied_rows'][1]['request'].__setitem__(2,True)),
  ('borrowed_scan',lambda p:p['end_receipt']['scan'].update(native_tick=0)),
 ]
 for name,mutate in mutations:
  h,p=prepared();mutate(p)
  try:h.commit(**p)
  except (AssertionError,KeyError,ValueError,TypeError):assert h.poisoned;negatives.append(name)
  else:raise AssertionError('EXPECTED_REFUSAL:'+name)
 try: history.commit(**params)
 except AssertionError:negatives.append('duplicate_commit')
 else:raise AssertionError('REPLAYED_COMMIT')
 # Pending proposal must not appear as historical applied action.
 h,p=prepared()
 try:h.previous_body_prefix()
 except AssertionError:negatives.append('pending_is_not_applied_history')
 else:raise AssertionError('PROPOSAL_AS_HISTORY')
 for name,bad in [('speed',[.11,0.,False]),('zero_speed_yaw',[0.,.01,False]),('stale',[.1,0.,True])]:
  h=AppliedHistory(episode_id=episode,origin_receipt=origin)
  try:h.propose(episode_id=episode,origin_receipt=origin,requests=[bad]*5)
  except AssertionError:assert h.poisoned;negatives.append('proposal_'+name)
  else:raise AssertionError('DOMAIN_ACCEPTED')
 return dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
  scope='COMMON_APPLIED_HISTORY_IMPLEMENTATION_SAVED_REAL_PREFIX_NOT_LIVE_FAIRNESS',
  passed_saved_data_checks=True,real_saved_applied_rows=5,real_saved_receipts=2,
  actual_body_request=[.1,0.,False],commit=value,negative_cases=negatives,
  saved_original_round_remains_technical_nonarrival=True,saved_replay_and_prefix_audit_not_reexecuted=True,
  native_virtual_policy_history_not_inferred_from_body_request=True,
  live186_producer_driver_capture_and_physical_fairness_qualified=False,
  full_runtime_source_closure_or_authenticity_proven=False,
  source_inputs_SHA256={str((P/n).relative_to(R)):sha for n,sha in PINS.items()},
  new_helper_SHA256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(__file__).with_name('history.py')]},
  original_controller_module_NN_render_Source_model_FFI_physics_replay_audit_calls=0,
  original_common120_mechanism20_new8_unchanged=True,provenance='LATE_LOCAL_NOT_REMOTE_COVERED')


if __name__=='__main__':
 try: result=execute()
 except Exception as error: result=dict(scope='SHARED_HISTORY_ERROR',first_error=repr(error),no_retry=True)
 raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n';assert len(raw)<=8192
 with OUT.open('xb') as stream:stream.write(raw)
 print(raw.decode(),end='')
