class StatelessTransitions:

 def route(self, receipt, path, segments, *, plan_id):
  pass

 def before_segment_stop(self, receipt):
  pass

 def after_segment_stop(self, receipt, *, origin_native, native):
  assert native == 2200 and receipt['packet']['native_tick'] == origin_native + native

 def commit(self, receipt, proposal, applied_rows):
  assert len(applied_rows) == 5

class Filter(StatelessTransitions):

 def __init__(self, *, method, task, source, np, save, build_request, client_factory):
  if method not in ('PSF', 'PCBF'):
   raise ValueError('EXACT_FILTER_METHOD_REQUIRED')
  (self.method, self.run_id) = (method, task['run_id'])
  (self.task, self.source, self.np, self.save) = (task, source, np, save)
  (self.build_request, self.client_factory) = (build_request, client_factory)
  self.client = None
  self.queries = 0
  self.capture_shared = None

 def bind_shared_sensor(self, capture):
  if self.queries or self.capture_shared is not None or not callable(capture):
   raise ValueError('ONE_SHARED_SENSOR_BEFORE_FIRST_QUERY')
  self.capture_shared = capture

 def propose(self, receipt, selected, *, causal, query):
  if query != self.queries:
   raise ValueError('FILTER_QUERY_SEQUENCE')
  if self.capture_shared is None:
   raise ValueError('LIVE_COMPLETE186_SHARED_SENSOR_NOT_CONNECTED')
  frame = self.build_request(self.np, receipt, None, selected, self.source, run_id=self.run_id, causal=causal)
  frame = shared_frame(frame, receipt, self.capture_shared(receipt), self.np, self.source)
  if frame['current']['method'] != self.method:
   raise ValueError('FILTER_METHOD_CROSSED_LANES')
  self.save(f'FILTER_QUERY_{query:04d}_INPUT.json', frame)
  if self.client is None:
   self.client = self.client_factory(self.save, frame)
   answer = self.client.query()
  else:
   answer = self.client.query(frame)
  self.queries += 1
  return answer['proposal']

 def close(self):
  if self.client is not None:
   self.client.close()

 def summary(self):
  return dict(method=self.method, native_optimizer_queries=self.queries, nominal='ORIGINAL_SHARED_PUBLIC_ROUTE_PP', output_projection='STRICT_UNCHANGED', role='IDEAL_KINEMATIC_FILTER_UNDER_ORIGINAL_PHYSICAL_SUPERVISOR')

class SCCR:
 method = 'SCCR'

 def __init__(self, *, task, controller, sampler, save, np):
  (self.run_id, self.controller, self.sampler) = (task['run_id'], controller, sampler)
  (self.save, self.np) = (save, np)
  self.queries = self.commits = 0
  self.closed = False

 def route(self, receipt, path, segments, *, plan_id):
  if plan_id != 0:
   raise ValueError('SCCR_UNQUALIFIED_PERSISTENT_ROUTE_TRANSITION')
  if len(segments) != 1:
   raise ValueError('SCCR_MULTI_SEGMENT_STOP_TRANSITION_UNQUALIFIED')
  np = self.np
  body = path[:, :2] + 0.3 * np.column_stack([np.cos(path[:, 2]), np.sin(path[:, 2])])
  if not np.array_equal(body.astype(np.float32), np.asarray(self.sampler.path, np.float32)):
   raise ValueError('SCCR_SHARED_PUBLIC_FRONTEND_MISMATCH')

 def propose(self, receipt, selected, *, causal, query):
  if query != self.queries or self.closed:
   raise ValueError('SCCR_QUERY_SEQUENCE_OR_CLOSED')
  record = self.sampler.capture(receipt)
  proposal = self.controller.propose(record, episode_id=self.run_id)
  self.save(f"SCCR_CP_{receipt['packet']['native_tick']:06d}_PROPOSAL.json", proposal)
  self.queries += 1
  return dict(proposal, raw_request=proposal['request'], actual_execution_permitted=False)

 def commit(self, receipt, proposal, applied_rows):
  committed = self.controller.commit(receipt['packet'], episode_id=self.run_id, token=proposal['token'], applied_rows=applied_rows)
  self.save(f"SCCR_CP_COMMIT_{receipt['packet']['native_tick']:06d}.json", committed)
  self.commits += 1

 def before_segment_stop(self, receipt):
  raise ValueError('SCCR_SUPERVISOR_STOP_MEMORY_TRANSITION_UNQUALIFIED')

 def after_segment_stop(self, *args, **kwargs):
  raise ValueError('SCCR_STOP_TRANSITION_MUST_REFUSE_BEFORE_PHYSICS')

 def close(self):
  if self.closed:
   return
  self.closed = True
  try:
   self.controller.close()
  finally:
   self.sampler.close()

 def summary(self):
  return dict(method=self.method, controller_identity='SCCR_CP_SHARED_ROUTE_V1', learned_queries=self.queries, actual_prefix_commits=self.commits, original_environment_equivalent=False, projected_command_adapter=True, route_transition_qualified=False, intermediate_stop_transition_qualified=False)


def shared_frame(frame, receipt, record, np, source):
 """Deliver a real producer's full observation; never synthesize sensor data."""
 import copy, hashlib, json
 from experiments.manual_four_lane.method_artifacts import verify_shared_frame, SHARED_PRODUCERS
 digest = lambda x: hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
 c = frame['current']; r = frame['request']; p = receipt['packet']
 if c['receipt_sha256'] != digest(receipt): raise ValueError('SHARED_SENSOR_FILTER_RECEIPT_BINDING')
 for value,key in ((c,'input_sha256'),(r,'request_sha256')):
  clean = dict(value); h = clean.pop(key)
  if digest(clean) != h: raise ValueError('ORIGINAL_FILTER_FRAME_DIGEST')
 sensor = record['sensor_packet']; proof = sensor['producer_proof']; k = p['native_tick']
 if record['receipt'] != receipt or digest(sensor) != record['sensor_packet_sha256']:
  raise ValueError('SHARED_SENSOR_RECEIPT_OR_PACKET')
 if (sensor['native'] != k or sensor['sim_time'] != p['sim_time'] or sensor['body'] != p['body']
     or c['native'] != r['origin_native'] or c['native'] != k or c['sim_time'] != p['sim_time']
     or c['pose'] != p['body'][:3] or c['run_id'] != r['run_id'] or c['run_id'] != proof['episode_id']
     or c['method'] != r['method'] or c['method'] not in ('PSF','PCBF')
     or not record['actual_state_qpos_qvel_ctrl_mocap_time_byte_exact']
     or not proof['actual_fresh_sensor'] or not proof['no_hidden_actor_truth'] or proof['native'] != k):
  raise ValueError('SHARED_SENSOR_FRESH_EPISODE_MEASURED_ORIGIN')
 counts = record['model_counts']
 if counts['inflight'] is not None or counts['forward_attempts'] != counts['forward_returns']:
  raise ValueError('SHARED_SENSOR_INCOMPLETE_PRODUCER')
 values = np.asarray(record['observation186'],dtype='<f4')
 if values.shape != (186,) or not np.isfinite(values).all(): raise ValueError('COMPLETE186_FINITE_FLOAT32')
 public = dict(schema='SOURCE_BOUND_COMPLETE186_FILTER_DELIVERY_V1',native_tick=k,sim_time=p['sim_time'],
  episode_id=proof['episode_id'],origin_packet_sha256=receipt['packet_sha256'],
  sensor_packet_sha256=record['sensor_packet_sha256'],producer_sources={n:source[n]for n in SHARED_PRODUCERS},
  complete186_f32_le_hex=values.tobytes().hex(),
  measured_packet=copy.deepcopy(p),causal_scan=copy.deepcopy(receipt['scan']),
  public_body_path=copy.deepcopy(sensor['path_world']),whole_goal_xy=copy.deepcopy(sensor['goal_xy']),physical_authority=False)
 result = copy.deepcopy(frame); c = result['current']; r = result['request']
 c.pop('input_sha256'); c['shared_information'] = public; c['input_sha256'] = digest(c)
 r.pop('request_sha256'); r['input_sha256'] = c['input_sha256']
 r['shared_information_sha256'] = digest(public); r['request_sha256'] = digest(r)
 verify_shared_frame(result, source)
 return result
