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

 def __init__(self, *, method, task, source, np, save, build_request, client_factory, v=None, out=None):
  if method not in ('PSF', 'PCBF', 'PRIEST'):
   raise ValueError('EXACT_FILTER_METHOD_REQUIRED')
  (self.method, self.run_id) = (method, task['run_id'])
  (self.task, self.source, self.np, self.save) = (task, source, np, save)
  (self.build_request, self.client_factory) = (build_request, client_factory)
  self.client = None
  self.queries = 0
  self.capture_shared = None
  self.sampler = None
  self.vehicle, self.out = v, out
  self.virtual, self.previous_commit = [0.,0.], None
  self.pending = None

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
  self.pending = answer['proposal']
  return self.pending

 def previous_action(self):
  import copy
  if self.pending is not None: raise ValueError('FILTER_SENSOR_UNCOMMITTED_PREFIX')
  return dict(virtual_action=self.virtual.copy(),units='virtual_steer_rad_and_wheel_rad_s',
   commit=copy.deepcopy(self.previous_commit),episode_id=self.run_id)

 def route(self, receipt, path, segments, *, plan_id):
  if plan_id != 0: raise ValueError('FILTER_SHARED_SENSOR_ROUTE_CHANGE_UNQUALIFIED')
  np=self.np
  body=path[:,:2]+.3*np.column_stack([np.cos(path[:,2]),np.sin(path[:,2])])
  if not np.array_equal(body.astype(np.float32),np.asarray(self.sampler.path,np.float32)):
   raise ValueError('FILTER_SHARED_PUBLIC_FRONTEND_MISMATCH')

 def record_prefix(self, receipt, rows):
  import math,json,hashlib
  from experiments.manual_four_lane.filter_client import virtual_geometry
  k=receipt['packet']['native_tick'];request=rows[0]['request']
  expected=[dict(episode_id=self.run_id,before_native=k-5+i,request=request,applied=True)for i in range(5)]
  if k<5 or len(rows)!=5 or rows!=expected: raise ValueError('FILTER_SENSOR_ACTUAL_PREFIX')
  base,radius=virtual_geometry(self.source);v,w,stale=request
  if stale or abs(v)>.1 or abs(w)>abs(v)/1.32+1e-12: raise ValueError('FILTER_SENSOR_COMMAND_DOMAIN')
  self.virtual=[math.atan(base*w/v)if v else 0.,v/radius]
  digest=lambda x:hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
  self.previous_commit=dict(origin_native=k-5,end_native=k,applied_prefix_sha256=digest(rows),episode_id=self.run_id)
  self.save(f'SCCR_CP_COMMIT_{k:06d}.json',self.previous_action())

 def commit(self, receipt, proposal, applied_rows):
  if self.pending is None or proposal!=self.pending or proposal['origin_native']+5!=receipt['packet']['native_tick']:
   raise ValueError('FILTER_SENSOR_FOREIGN_PROPOSAL')
  if any(r['request']!=proposal['raw_request']for r in applied_rows): raise ValueError('FILTER_SENSOR_UNAPPLIED_PROPOSAL')
  self.pending=None
  self.record_prefix(receipt,applied_rows)

 def before_segment_stop(self, receipt):
  if self.pending is not None: raise ValueError('FILTER_SENSOR_PENDING_BEFORE_STOP')

 def after_segment_stop(self, receipt, *, origin_native, native):
  k=receipt['packet']['native_tick'];v=self.vehicle
  if native!=2200 or k!=origin_native+native or v.count!=k or len(v.commands)!=k:
   raise ValueError('FILTER_SENSOR_INCOMPLETE_STOP')
  if any([r[1],r[2],r[5]]!=[0.,0.,False]for r in v.commands[origin_native:k]):
   raise ValueError('FILTER_SENSOR_NONZERO_STOP_PREFIX')
  rows=[dict(episode_id=self.run_id,before_native=k-5+i,request=[r[1],r[2],r[5]],applied=True)for i,r in enumerate(v.commands[k-5:k])]
  self.record_prefix(receipt,rows)

 def close(self):
  try:
   if self.client is not None:self.client.close()
  finally:
   if self.sampler is not None:self.sampler.close()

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


def shared_frame(*args):
 from experiments.manual_four_lane.assembly import shared_frame as build
 return build(*args)
