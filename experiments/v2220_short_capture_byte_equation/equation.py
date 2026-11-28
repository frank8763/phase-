"""Conditional original-writer cost equation; never a capacity grant."""
import ast
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import struct
import zipfile

R=Path(__file__).resolve().parents[2]
OUT=R/'runs/v2152_weekend_research_program/SHORT_CAPTURE_BYTE_EQUATION.json'
PINS={
 'runs/v2180_fresh_projection_component/components/PROJ/actual/physics/NATIVE_TRACE.npz':'07890551f59da123782f4431668f30dc278da9994188b9167bd4cc1b50c20351',
 'runs/v2181_combined_close_reservation/CAPACITY_CANDIDATE.json':'b42ba4e5bf69871052b0b35f53963a6dba6058af36b08fbedbb930c5c4e70a1e',
 'experiments/v858_nav2_verified/vehicle.py':'bc1d52585fef8fee8885ae0ec70ae5db9e6a128e41af84238a3b93492c853add',
 'experiments/v1439_actual_ros_startup_close/capture_budget.py':'9fb6b8f493a9978ecc6768ef551d7b82b6e4c60771fe8e7500cb2fa2efd1610c',
}
M=1048576
N=500+2200+200
SCANS=3+math.ceil(N/5)+4


def round_block(value):
 return (value+4095)//4096*4096


def execute():
 assert os.sched_getaffinity(0)=={0} and not OUT.exists()
 signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('EQUATION120S')))
 signal.alarm(120)
 for name,digest in PINS.items():
  h=hashlib.sha256()
  with (R/name).open('rb') as stream:
   for block in iter(lambda:stream.read(M),b''):h.update(block)
  assert h.hexdigest()==digest,'PIN_MISMATCH'
 source=ast.parse((R/'experiments/v1439_actual_ros_startup_close/capture_budget.py').read_text())
 cls=next(n for n in source.body if isinstance(n,ast.ClassDef) and n.name=='CaptureBudget')
 update=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='update')
 pending=next(n for n in ast.walk(update) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='pending' for t in n.targets))
 assert ast.unparse(pending.value)=='2 * (self.raw + self.encoded) + 262144'
 shapes={}
 with zipfile.ZipFile(R/next(iter(PINS))) as archive:
  assert len(archive.infolist())==8
  for item in archive.infolist():
   with archive.open(item) as stream:
    assert stream.read(6)==b'\x93NUMPY'
    version=tuple(stream.read(2));assert version in {(1,0),(2,0)}
    width=2 if version==(1,0) else 4
    length=struct.unpack('<H' if width==2 else '<I',stream.read(width))[0]
    assert length<=4096
    header=ast.literal_eval(stream.read(length).decode('latin1'))
    assert header['descr']=='<f8' and header['fortran_order'] is False
    assert header['shape'][0]==2315
    shapes[item.filename[:-4]]=list(header['shape'][1:])
 native_scalars=sum(math.prod(shape) for shape in shapes.values())
 assert native_scalars==60
 state_keys=('time','qpos','qvel','ctrl','mocap_pos','mocap_quat')
 state_scalars=sum(math.prod(shapes[key]) for key in state_keys)
 assert state_scalars==58
 b=json.loads((R/list(PINS)[1]).read_text())
 room=b['limit_bytes']-b['all_prior_evidence_upper_bytes']-b['metadata_bytes']-b['preparation_bytes']-(272+512)*M
 assert room==39813120
 raw=N*native_scalars*8
 # [gid,gid,"classification",finite_distance]: generous conditional widths.
 contact_entry=2*4+64+32+8
 contact_intercept=2+16
 capture_intercept=2*(raw+(N+1)*contact_intercept+N*(256+16)+SCANS*(4096+16))+262144
 capture_per_contact=2*(N+1)*contact_entry
 # Exact original quota.save_npz admission formula, conditional array shapes.
 nplus1_raw=(N+1)*state_scalars*8
 nplus1_admit=2*round_block(nplus1_raw)+65536+8192*len(state_keys)
 journal_atomic=2*round_block(N*1024+2)+8192
 fixed=16*M+M+65536+nplus1_admit+journal_atomic
 # Retaining every V2219 before/native/final snapshot needs an independent
 # bounded sink. This cost is deliberately not silently assumed to be zero.
 observer_json_atomic=2*round_block(N*12800+2)+8192
 feasible_without=max(-1,(room-fixed-capture_intercept)//capture_per_contact)
 feasible_with=max(-1,(room-fixed-capture_intercept-observer_json_atomic)//capture_per_contact)
 rows=[]
 for count in (0,4,69):
  capture=capture_intercept+capture_per_contact*count
  rows.append(dict(conditional_contacts_per_row=count,capture_hold_bytes=capture,
                   fixed_closure_plus_capture_bytes=fixed+capture,
                   remaining_before_all_online_evidence_bytes=room-fixed-capture,
                   plus_full_attempt_JSON_peak_bytes=fixed+capture+observer_json_atomic))
 return dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
  scope='NEW_SHORT500_ORIGINAL_SCHEMA_CONDITIONAL_COST_EQUATION_NOT_CAPTURE_OR_SOURCE_QUALIFICATION',
  scalar_shape_read_without_array_payload=True,native_scalar_shapes=shapes,
  native_scalar_count=native_scalars,fullstate_scalar_count=state_scalars,
  planned_normal=500,planned_stop=2200,error_stop=200,necessary_integration_envelope=N,
  conditional_max_scans=SCANS,unchanged_root_room_bytes=room,
  conditional_contact_entry_bytes=contact_entry,capture_hold_affine_intercept=capture_intercept,
  capture_hold_affine_per_contact=capture_per_contact,conditional_fixed_initializer_closure_bytes=fixed,
  original_initializer_admission_reservation_bytes=16*M,nplus1_quota_admission_bytes=nplus1_admit,
  conditional_journal_atomic_peak_bytes=journal_atomic,
  full_attempt_JSON_atomic_peak_if12800Bperattempt=observer_json_atomic,
  largest_conditional_contact_count_without_online_evidence_or_observer=feasible_without,
  largest_conditional_contact_count_with_full_observer_JSON=feasible_with,rows=rows,
  admission=False,future_contact_cardinality_proven=False,
  future_initialized_model_shape_and_IDs_proven=False,
  command_scan_journal_and_attempt_JSON_widths_are_conditional_not_proven=True,
  full_attempt_sink_not_implemented_or_IO_qualified=True,
  unresolved_nonfinite_scalar_failure_handling=True,
  online_predictive_payloads_metadata_and_audit_cost_excluded=True,
  reference69_not_reachable_or_minimum_contact_claim=True,
  result_is_not_universal_infeasibility_or_new_credit=True,
  new_codec_or_layout_or_old_IO_rerun=False,
  old_modules_Source_model_NN_render_FFI_physics_replay_scientific_audit=0,
  source_SHA256=PINS,helper_SHA256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
  original_common120_mechanism20_new8_unchanged=True,provenance='LATE_LOCAL_NOT_REMOTE_COVERED')


if __name__=='__main__':
 try: result=execute()
 except Exception as error: result=dict(scope='SHORT_CAPTURE_EQUATION_ERROR',first_error=repr(error),admission=False,no_retry=True)
 raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()+b'\n'
 assert len(raw)<=8192
 with OUT.open('xb') as stream:stream.write(raw)
 print(raw.decode(),end='')
