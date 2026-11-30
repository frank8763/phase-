"""Independent complete journal/stream/reply audit; no solver or model calls."""
import hashlib
import json
import os
from pathlib import Path
from experiments.v2334_four_lane_io.console import MAX_FILE_BYTES, reads

def identity(path):
 p = Path(path)
 if p.is_symlink() or not p.is_file():
  raise ValueError('CONSOLE_REGULAR_FILE_REQUIRED')
 s = p.stat()
 return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)

def audit(out, read):
 out = Path(out)
 meta = read(out / 'FILTER_NATIVE_CONSOLE.json')
 report = meta['lossless_journal']
 path = out / 'FILTER_NATIVE_CONSOLE.phlog'
 before = identity(path)
 if before[2] > MAX_FILE_BYTES or before[2] != report['file_bytes']:
  raise ValueError('CONSOLE_FILE_SIZE')
 (raw_hash, observed_hash) = (hashlib.sha256(), hashlib.sha256())
 streams = [hashlib.sha256(), hashlib.sha256()]
 (counts, buffers) = ([0, 0], [bytearray(), bytearray()])
 (replies, closed, errors) = ([], [], [])
 count = total = 0
 with path.open('rb') as f:
  for block in iter(lambda : f.read(1048576), b''):
   raw_hash.update(block)
  f.seek(0)
  for (channel, data) in reads(f):
   observed_hash.update(data)
   streams[channel].update(data)
   counts[channel] += len(data)
   count += 1
   total += len(data)
   buf = buffers[channel]
   buf.extend(data)
   while b'\n' in buf:
    (line, _, rest) = buf.partition(b'\n')
    buf[:] = rest
    for (prefix, target) in ((b'FILTER_REPLY ', replies), (b'FILTER_CLOSED ', closed), (b'FILTER_ERROR ', errors)):
     if line.startswith(prefix):
      if channel != 0:
       raise ValueError('FILTER_PROTOCOL_ON_STDERR')
      target.append(json.loads(line[len(prefix):]))
 if identity(path) != before:
  raise ValueError('CONSOLE_CHANGED_DURING_INDEPENDENT_AUDIT')
 expected = dict(file_sha256=raw_hash.hexdigest(), observed_bytes_sha256=observed_hash.hexdigest(), data_bytes=total, reads=count, stream_bytes=counts, stream_sha256=[h.hexdigest() for h in streams])
 if any((report[k] != value for (k, value) in expected.items())):
  raise ValueError('CONSOLE_JOURNAL_DIGEST_OR_READ_ACCOUNTING')
 if meta['original_reads'] != count or meta['bytes'] != total or meta['sha256'] != observed_hash.hexdigest():
  raise ValueError('CONSOLE_CLIENT_VS_INDEPENDENT_ACCOUNTING')
 saved = sorted(out.glob('FILTER_QUERY_*_RESULT.json'))
 if len(saved) != meta['queries'] or len(replies) < len(saved):
  raise ValueError('CONSOLE_SAVED_QUERY_COUNT')
 for (i, p) in enumerate(saved):
  if p.name != f'FILTER_QUERY_{i:04d}_RESULT.json' or read(p) != replies[i]:
   raise ValueError('CONSOLE_ACTUAL_REPLY_VS_SAVED_RESULT')
 clean = bool(meta['streams_reached_EOF'] and meta['returncode'] == 0)
 if clean:
  if errors or len(closed) != 1 or len(replies) != len(saved):
   raise ValueError('CONSOLE_CLEAN_PEER_TERMINAL_PROTOCOL')
  if any(buffers) or read(out / 'FILTER_NATIVE_CLOSED.json') != closed[0]:
   raise ValueError('CONSOLE_CLEAN_PEER_CLOSE_BYTES')
 return dict(scope='INDEPENDENT_EXACT_CONSOLE_AND_ACTUAL_WIRE_REPLIES', exact_observed_bytes=True, exact_streams_and_read_boundaries=True, actual_saved_reply_matches=len(saved), uncommitted_reply_count=len(replies) - len(saved), peer_EOF_reported=meta['streams_reached_EOF'], clean_peer_closed=clean, input_sha256=raw_hash.hexdigest(), new_solver_model_native_calls=0)


def patch_filter(raw):
 from experiments.manual_four_lane.auditor_source import change
 raw=change(raw,b'  assert rebuilt==saved',b"  from experiments.manual_four_lane.assembly import shared_frame\n  rebuilt=shared_frame(rebuilt,original_receipt,read(out/f'SCCR_UNION_{k:06d}.json'),np,source)\n  assert rebuilt==saved")
 return change(raw,b" answer['lossless_metadata_pack']=",b" answer['shared_sensor_audit']=audit_shared_sensor(np,out,task,source,read,load,generic)\n answer['lossless_metadata_pack']=").replace(b'from pathlib import Path',b'from experiments.manual_four_lane.audit_console import audit_shared_sensor\nfrom pathlib import Path',1)


def filter_union_body():
 from experiments.manual_four_lane.auditor_source import union_auditor,change
 raw=union_auditor()
 raw=change(raw,b"record['actor_outputs_used_for_controller_proposal']is True ",b"record['actor_outputs_used_for_controller_proposal']is False ")
 raw=change(raw,b'route,previous_wp,previous):',b'route,previous_wp,previous,frame_index=None):')
 return change(raw,b'index=k//5',b'index=frame_index')


def audit_shared_sensor(np,out,task,source,read,load,generic):
 import math
 from experiments.manual_four_lane.filter_client import virtual_geometry
 from experiments.manual_four_lane.method_artifacts import verify_shared_frame
 from context import R,digest
 C=R/'experiments/v2176_sccr_common_plant_component'
 union=load('independent_filter_sensor_arithmetic',C/'union_audit.py')
 depth=load('independent_filter_camera_bytes',C/'depth.py')
 base,radius=virtual_geometry(source)
 if not (out/'SCCR_UNION_PUBLIC_ROUTE.json').exists():return dict(frames=[],sampler_not_initialized=True)
 route=read(out/'SCCR_UNION_PUBLIC_ROUTE.json')
 inputs=sorted(out.glob('FILTER_QUERY_*_INPUT.json'));sensors=sorted(out.glob('SCCR_UNION_[0-9][0-9][0-9][0-9][0-9][0-9].json'))
 assert len(inputs)==len(sensors),'UNCOMMITTED_FILTER_SENSOR_RECORD'
 previous_wp=0;rows=[];journal=generic['journal']
 with np.load(out/'FULL_STATE_NPLUS1.npz')as full:
  for i,path in enumerate(inputs):
   frame=read(path);shared=verify_shared_frame(frame,source);k=frame['current']['native']
   virtual=[0.,0.];commit=None
   if k:
    prefix=journal[k-5:k];assert len(prefix)==5 and all(r['applied']for r in prefix)
    requests=[r['request']for r in prefix];assert all(r==requests[0]for r in requests)
    v,w,stale=requests[0];assert not stale and abs(v)<=.1 and abs(w)<=abs(v)/1.32+1e-12
    virtual=[math.atan(base*w/v)if v else 0.,v/radius]
    applied=[dict(episode_id=task['run_id'],before_native=k-5+j,request=r,applied=True)for j,r in enumerate(requests)]
    commit=dict(origin_native=k-5,end_native=k,applied_prefix_sha256=digest(applied),episode_id=task['run_id'])
   previous=dict(virtual_action=virtual,units='virtual_steer_rad_and_wheel_rad_s',commit=commit,episode_id=task['run_id'])
   depth.audit_saved(np,out,k,source)
   record=read(out/f'SCCR_UNION_{k:06d}.json');receipt=read(out/f'cycle_{k:06d}_origin.json')['receipt']
   assert shared['sensor_packet_sha256']==record['sensor_packet_sha256']
   assert bytes.fromhex(shared['complete186_f32_le_hex'])==np.asarray(record['observation186'],dtype='<f4').tobytes()
   row,previous_wp=union.verify_record(np,task,k,record,read(out/f'SCCR_UNION_PRIVATE_{k:06d}.json'),receipt,read(out/f'SCCR_DEPTH_{k:06d}.json')['packet'],generic['setup'],full['mocap_pos'][k],full['mocap_quat'][k],route,previous_wp,previous,frame_index=i)
   if k:assert read(out/f'SCCR_CP_COMMIT_{k:06d}.json')==previous
   rows.append(row)
 return dict(frames=rows,actual_source_bound_features=True,policy_or_renderer_reexecuted=False,new_model_or_solver_calls=0)


def qualify_sensor_bytes(np,v,task,source,out,load,read,receipt,record):
 from context import R
 C=R/'experiments/v2176_sccr_common_plant_component'
 depth=load('zero_native_independent_depth',C/'depth.py')
 depth.audit_saved(np,out,0,source)
 union=load('zero_native_independent_union',C/'union_audit.py')
 previous=dict(virtual_action=[0.,0.],units='virtual_steer_rad_and_wheel_rad_s',commit=None,episode_id=task['run_id'])
 row,wp=union.verify_record(np,task,0,record,read(out/'SCCR_UNION_PRIVATE_000000.json'),receipt,
  read(out/'SCCR_DEPTH_000000.json')['packet'],read(out/'physics/SETUP.json'),
  np.asarray(v.d.mocap_pos).copy(),np.asarray(v.d.mocap_quat).copy(),read(out/'SCCR_UNION_PUBLIC_ROUTE.json'),0,previous,frame_index=0)
 return row
