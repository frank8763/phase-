import concurrent.futures,math as Z,os,sys
MAX_QUERIES=11520
MAX_PLANS=12
MAX_SEGMENT_STOPS=12
def aa(packet,selected):
 b=packet['body']
 W=[b[0]-0.3*Z.cos(b[2]),b[1]-0.3*Z.sin(b[2])]
 p=selected['poses'][-1]
 return Z.dist(W,p[:2])<=0.08 and abs(Z.atan2(Z.sin(b[2]-p[2]),Z.cos(b[2]-p[2])))<=0.15
def run(v,binding,task,source,out,save,quota,refresh,*,provider):
 from context import R,C,read,load,digest,METHOD,SOURCE,DEPARTURE_QUALIFICATION
 if provider.method!=METHOD or provider.run_id!=task['run_id']:
  raise ValueError('PROVIDER_METHOD_OR_EPISODE_MISMATCH')
 (q,np)=(binding['q'],binding['q'].np)
 M=read(out/'physics/SETUP.json')
 Q=np.asarray(task['goal_xy'])
 assert M['known']==read(R/'experiments/v855_renewal_worker/KNOWN_FIELD.json')
 c=load('common_original_observation',C/'observation.py')
 l=load('common_original_full_response',C/'response.py')
 z=load('common_original_causal_tracker',R/'experiments/v1024_full_route_execution/causal.py')
 j=z.Evidence(M['known'])
 y=sys.path[:]
 sys.path.insert(0,str(R/'experiments/v1370_overnight_controller_matrix'))
 try:
  L=load('observed_route',R/'experiments/v1370_overnight_controller_matrix/observed_route.py')
  m=load('common_singlegear_segments',R/'experiments/v1370_overnight_controller_matrix/segments.py')
 finally:
  sys.path[:]=y
 S=t=None
 o=set()
 s=A=N=0
 I=[]
 (r,d)=(-1,0)
 departure_start=None
 departure_gear=None
 def ab():
  nonlocal S
  S=c.scan_only(v.scan(),v.count,float(v.d.time))
  j.update(S)
  return S
 def ac():
  nonlocal t
  if S is None or S['native_tick']!=v.count:
   ab()
  t=c.acquire(v,binding,S)
  if v.count not in o:
   save(f'cycle_{v.count:06d}_origin.json',dict(origin_native=v.count,receipt=t))
   o.add(v.count)
  else:
   assert read(out/f'cycle_{v.count:06d}_origin.json')['receipt']==t
  return t
 def ad(requests,label):
  p=t['packet']
  cs=None if j.first is None else j.source(v)
  (K,ss,uu,mm)=l.prove(q,M,p,requests,Q,cs)
  K.update(origin_packet_sha256=digest(p),receipt=t,executed_native=0,arrays=f'cycle_{v.count:06d}_{label}.npz')
  K['hybrid_evidence']=binding['predictive_arrays'].persist(K,dict(states=ss,controls=uu,memory=mm,requests=np.asarray(requests,float)))
  T=f'cycle_{v.count:06d}_{label}.json'
  save(T,K)
  return(K,ss,T)
 def ae(request,ss,i,phase):
  v.adapter.parked_target=None
  v._chain_phase=phase
  v.step(*request)
  w=np.asarray(q.initial(binding['packet'](v))['state'])
  e=w-ss[i+1]
  assert np.linalg.norm(e[:2])<=0.04 and abs(Z.atan2(Z.sin(e[2]),Z.cos(e[2])))<=0.035 and(abs(e[6])<=0.015),'COMMON_ACTUAL_RESPONSE_TRACKING_REFUSED'
 def af(goal_stop=False):
  nonlocal N
  B=v.count
  label='goal_stop'if goal_stop else'segment_stop'
  requests=[[0.0,0.0,False]for _ in range(2200)]
  (K,ss,T)=ad(requests,label)
  assert K['passed'],'COMMON_CURRENT_MEASURED_COMPLETE_STOP_REFUSED'
  if goal_stop:
   assert K['original_whole_checks']['goal_upper'],'COMMON_WHOLE_GOAL_STOP_REFUSED'
  else:
   assert N<MAX_SEGMENT_STOPS,'COMMON_SEGMENT_STOP_LIMIT'
   provider.before_segment_stop(t)
   N+=1
  for(i,request)in enumerate(requests):
   ae(request,ss,i,'FILTER_ORIGINAL_GOAL_STOP'if goal_stop else'FILTER_SEGMENT_COMPLETE_STOP')
   if v.count%5==0:
    ab()
  save(f'cycle_{B:06d}_executed.json',dict(kind='whole_goal_stop'if goal_stop else'segment_stop',origin_native=B,executed_native=2200,proof=T))
  assert binding['old'].previous.stopped(binding['packet'](v))
  binding['recording_lifecycle'].stopped_verified(goal_stop)
  if not goal_stop:
   provider.after_segment_stop(ac(),origin_native=B,native=2200)
 def ag():
  nonlocal r,d
  assert len(I)<MAX_PLANS,'COMMON_PUBLIC_ROUTE_PLAN_LIMIT'
  P=t['packet']['body']
  def ah():
   os.sched_setaffinity(0,{4})
   return L.propose(M['known'],P,task['goal_xy'],None,guard=0.22)
  with concurrent.futures.ThreadPoolExecutor(max_workers=1)as V:
   (U,D)=V.submit(ah).result(timeout=30)
  Y=dict(origin_native=v.count,body=P,path=None if U is None else U.tolist(),report=D,public_static_planner_only=True)
  save(f'FILTER_PLAN_{len(I):02d}_PROPOSAL.json',Y)
  assert U is not None,'COMMON_NOMINAL_PATH_NOT_FOUND'
  (O,f)=L.revalidate(M['known'],U,P,None,guard=0.22)
  assert O,'COMMON_CURRENT_PATH_REVALIDATION_REFUSED'
  selected=m.split(U)
  (r,d)=(len(I),0)
  I.append(selected)
  save(f'FILTER_PLAN_{r:02d}.json',dict(**Y,segments=selected,validation=f))
  provider.route(t,U,selected,plan_id=r)
 try:
  ac()
  assert v.count==0 and(not t['packet']['dynamic_discovered'])
  ag()
  if DEPARTURE_QUALIFICATION:
   from experiments.manual_dec01_remaining.priest_departure import TRANSITION_ROOTS, qualification, movement, KMAX
   _, departure_queries=qualification(SOURCE.name)
   departure_start=t['packet']['body']
   departure_gear=I[0][0]['gear']
  while s<MAX_QUERIES:
   assert v.count<=57600 and A<=57600,'COMMON_PHYSICAL_NATIVE_LIMIT'
   if s and s%50==0:
    refresh('STOPPED_EVENT_PREPARATION')
   if t['packet']['native_tick']!=v.count:
    ac()
   if DEPARTURE_QUALIFICATION and s==departure_queries:
    departure=movement(departure_start,t['packet']['body'],departure_gear)
    if SOURCE.name in TRANSITION_ROOTS:
     turns=sum(v.commands[tick][2]!=0.0 for tick in range(60,v.count,5))
     body=t['packet']['body']
     departure.update(nonzero_turn_commands=turns,
                      passed=bool(departure['passed'] and turns and abs(body[4])<=abs(body[3])*KMAX+1e-12))
    af()
    return dict(passed=departure['passed'],departure_qualification=True,departure=departure,
                component_complete_original_stop=True,whole_goal_with_original_stop=False,
                actual_original_goal_reached=False,whole_navigation_passed=False,complete_zero_stop_native=2200,
                actual_native=v.count,normal_native=A,continuous_current_queries=s,plans=len(I),
                segment_stops=N,formal_trial=False,exposed_development=True,method=METHOD,provider=provider.summary())
   if Z.dist(t['packet']['body'][:2],task['goal_xy'])<=0.3:
    af(True)
    h=Z.dist(binding['packet'](v)['body'][:2],task['goal_xy'])
    assert h<=0.45,'COMMON_ORIGINAL_ACTUAL_GOAL_DISTANCE_REFUSED'
    return dict(passed=True,component_complete_original_stop=True,whole_goal_with_original_stop=True,actual_original_goal_reached=True,whole_navigation_passed=True,complete_zero_stop_native=2200,actual_native=v.count,normal_native=A,continuous_current_queries=s,plans=len(I),segment_stops=N,original_goal_distance_m=h,formal_trial=False,exposed_development=True,method=METHOD,provider=provider.summary())
   selected=I[r][d]
   if DEPARTURE_QUALIFICATION:
    assert selected['gear']==departure_gear and N==0,'PRIEST_DEPARTURE_UNCHANGED_GEAR_REQUIRED'
   if aa(t['packet'],selected):
    af()
    ac()
    d+=1
    if d==len(I[r]):
     ag()
    else:
     (ok,E)=m.validate(I[r][d],t['packet']['body'],M['known'],None,guard=0.22)
     save(f'FILTER_HANDOFF_{N:02d}.json',dict(plan=r,segment=d,origin_native=v.count,validation=E))
     assert ok,'COMMON_MEASURED_GEAR_HANDOFF_REFUSED'
    continue
   H=load('common_measured_route_projection',C/'nominal.py').reanchor(t['packet'],selected)
   J=np.asarray(H['poses'],float)
   (O,f)=L.revalidate(M['known'],np.column_stack([J,np.full(len(J),H['gear'])]),t['packet']['body'],None,guard=0.22)
   save(f'FILTER_QUERY_{s:04d}_ROUTE.json',dict(selected=H,validation=f,plan=r,segment=d))
   assert O,'COMMON_NOMINAL_CURRENT_ROUTE_REVALIDATION_REFUSED'
   cs=None if j.first is None else j.source(v)
   a=None if cs is None else dict(source_native_tick=j.last_scan['native_tick'],source_sim_time=j.last_scan['time'],periodic=cs['periodic'])
   quota.admit(2*1024**2,'COMMON_NATIVE_AND_COMPLETE_PREDICTIONS_HEADROOM')
   k=provider.propose(t,H,causal=a,query=s)
   (G,B)=(s,v.count)
   s+=1
   save(f'FILTER_QUERY_{G:04d}_PROPOSAL.json',k)
   assert k is not None,'COMMON_METHOD_NUMERICAL_OR_HARD_GEOMETRY_REFUSED'
   X=k['raw_request']
   if type(X)is not list or len(X)!=3 or any((type(x)not in(float,int)or not Z.isfinite(x)for x in X[:2]))or(X[2]is not False)or(k['origin_native']!=B)or(k['actual_execution_permitted']is not False):
    raise ValueError('COMMON_UNALTERED_PROPOSAL_DOMAIN')
   load('common_original_command_domain',R/'experiments/v1288_baseline_interface/contract.py').twist(*X[:2])
   assert v.count+5+2200+200<=60000,'COMMON_COMPLETE_STOP_AND_ERROR_RESERVE'
   (F,_,_)=ad([X.copy()for _ in range(10)]+[[0.0,0.0,False]for _ in range(2200)],'shadow')
   assert F['passed'],'COMMON_CURRENT_CYCLE_COMPLETE_STOP_REFUSED'
   (g,ss,T)=ad([X.copy()for _ in range(5)]+[[0.0,0.0,False]for _ in range(2200)],'admission_0')
   assert g['passed'],'COMMON_CURRENT_5_PLUS2200_REFUSED'
   for i in range(5):
    ae(X,ss,i,'FILTER_RECEDING_CURRENT')
   A+=5
   n=[]
   for(i,Y)in enumerate(v.commands[B:B+5]):
    w=[Y[1],Y[2],Y[5]]
    assert w==X,'COMMON_APPLIED_PROPOSAL_CHANGED'
    n.append(dict(episode_id=task['run_id'],before_native=B+i,request=w,applied=True))
   assert len(n)==5
   provider.commit(ac(),k,n)
   save(f'cycle_{B:06d}_executed.json',dict(kind='FILTER_control_cycle',origin_native=B,executed_native=5,query=G,proof=T))
   save('FILTER_CONTINUOUS_PROGRESS.json',dict(queries=s,normal_native=A,actual_native=v.count,plans=len(I),segment_stops=N,whole_navigation_passed=False,dynamic_discovered=j.first is not None))
  raise AssertionError('COMMON_CURRENT_QUERY_LIMIT_BEFORE_ORIGINAL_GOAL')
 finally:
  u=sys.exc_info()[0]is not None
  try:
   provider.close()
  except BaseException as error:
   if not u:
    raise
   binding.setdefault('native_peer_secondary_errors',[]).append(dict(stage='COMMON_PROVIDER_CLOSE',error=repr(error)))
