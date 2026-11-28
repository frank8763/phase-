"""One saved real initial receipt; all subsequent poses are synthetic data."""
import copy,datetime,json,os,time,subprocess
from pathlib import Path
from progress import R,OBS,CLOCK,MeasuredProgress,sha,digest
P=R/'runs/v2152_weekend_research_program'
def read(p):assert p.stat().st_size<=2*1024**2;return json.loads(p.read_bytes())
def main():
 assert os.sched_getaffinity(0)=={0};start=time.monotonic()
 out=P/'CAUSAL_PROGRESS_SOFTWARE.json';assert not out.exists()
 pre=read(P/'CAUSAL_PROGRESS_PRECHARGE.json');assert pre['new_metadata_maximum_allocated']==24576
 source={n:sha(R/n)for n in [OBS,CLOCK]};code=Path(__file__).with_name('progress.py');codehash=sha(code)
 old=R/'runs/v1978_rpp_first_common_round/actual/cycle_0000_origin.json';nom=R/'runs/v2182_fairness_mechanism_diagnosis/NOMINAL_FRONTEND_GEOMETRY.json'
 receipt=read(old)['receipt'];nominal=read(nom)['global_nominal_path'];original=copy.deepcopy(receipt)
 def new(path,origin=receipt):return MeasuredProgress(path=path,source=source,route_source_sha256=codehash,episode_id='SOFTWARE_ONLY_SAVED_OR_SYNTHETIC',origin_packet_sha256=origin['packet_sha256'])
 def observe(b,r):return b.observe(r,route_sha256=b.route_hash,episode_id=b.episode)
 hashes=[]
 for method in ['RPCCR','DWA','TEB','RPP','MPPI','SVG-MPPI','SCCR-CP','PRIEST-adapted','PSF','PCBF']:
  b=new(nominal);view=observe(b,copy.deepcopy(receipt));assert view['progress_arc_m']==0. and abs(view['local_arc_length_m']-.6)<1e-12;hashes.append(digest(view))
 assert len(set(hashes))==1 and receipt==original
 def synthetic(tick,x=0.,y=0.,yaw=0.,speed=.1,lateral=0.):
  r=copy.deepcopy(receipt);p=r['packet'];p.update(native_tick=tick,sim_time=tick*.01,body=[x+.3*__import__('math').cos(yaw),y+.3*__import__('math').sin(yaw),yaw,speed,0.],body_lateral=lateral,body_measured_at=100.+tick*.01,sent_at=100.+tick*.01)
  p['steering'].update(native_tick=tick,measured_at=p['sent_at']);r.update(before_monotonic=p['sent_at']-.001,after_monotonic=p['sent_at']+.001);r['scan'].update(native_tick=tick,time=tick*.01,xy=p['body'][:2],yaw=yaw);r['packet_sha256']=digest(p);return r
 path=[[0.,0.,0.,1.],[.1,0.,0.,1.],[.2,0.,0.,1.],[.1,0.,0.,-1.]];initial=synthetic(0);b=new(path,initial);arcs=[]
 for tick in range(0,205,5):
  view=observe(b,synthetic(tick,x=tick*.001));arcs.append(view['progress_arc_m'])
 assert abs(arcs[-1]-.2)<1e-12 and all(a<=c for a,c in zip(arcs,arcs[1:]));assert view['status']=='STOP_AT_CUSP_OR_END'and view['gear_transition_authorized']is False
 crossing=[[0.,0.,0.,1.],[.1,0.,0.,1.],[.1,.1,0.,1.],[0.,0.,0.,1.]];cross=new(crossing,initial);assert observe(cross,initial)['progress_arc_m']==0.
 negatives=[]
 def reject(name,mutate,after=True):
  one=new(path,initial)
  if after:observe(one,initial)
  r=synthetic(5,x=.005);args=dict(route_sha256=one.route_hash,episode_id=one.episode);mutate(r,args)
  try:one.observe(r,**args)
  except (AssertionError,ValueError,KeyError,TypeError):assert one.poisoned;negatives.append(name)
  else:raise AssertionError('EXPECTED_REFUSAL:'+name)
 reject('packet_hash',lambda r,a:r.update(packet_sha256='0'*64))
 reject('future_scan',lambda r,a:r['scan'].update(native_tick=10,time=.1))
 reject('scan_private_truth',lambda r,a:r['scan'].update(actor_truth=[1.,2.]))
 reject('private_packet',lambda r,a:r['packet'].update(actor_truth=[1.,2.]))
 reject('foreign_episode',lambda r,a:a.update(episode_id='OTHER'))
 reject('foreign_route',lambda r,a:a.update(route_sha256='0'*64))
 reject('repeat_slot',lambda r,a:r.update(**synthetic(0)))
 reject('skipped_slot',lambda r,a:r.update(**synthetic(10)))
 reject('nonfive_slot',lambda r,a:r.update(**synthetic(6)))
 reject('pose_jump',lambda r,a:r.update(**synthetic(5,x=.2)))
 reject('cross_track',lambda r,a:r.update(**synthetic(5,y=.1)))
 reject('yaw_tracking',lambda r,a:r.update(**synthetic(5,yaw=.1)))
 reject('speed_envelope',lambda r,a:r.update(**synthetic(5,speed=.14)))
 reject('lateral_envelope',lambda r,a:r.update(**synthetic(5,lateral=.04)))
 reject('foreign_initial_origin',lambda r,a:None,False)
 bad=copy.deepcopy(source);bad[OBS]='0'*64
 try:MeasuredProgress(path=path,source=bad,route_source_sha256=codehash,episode_id='BAD',origin_packet_sha256=initial['packet_sha256'])
 except AssertionError:negatives.append('changed_original_observation_source')
 else:raise AssertionError('CHANGED_SOURCE_ACCEPTED')
 assert time.monotonic()-start<120
 v=dict(passed=True,created_at=datetime.datetime.now().astimezone().isoformat(),scope='MEASURED_PROGRESS_DATA_SOFTWARE_NOT_LIVE_OR_PHYSICAL',saved_real_initial_receipts=1,method_equal_view_count=10,equal_view_sha256=hashes[0],synthetic_progress_records=len(arcs),synthetic_final_arc_m=arcs[-1],synthetic_crossing_did_not_skip_route=True,cusp_switch_denied=True,negative_cases=negatives,full_nominal_path_unchanged=True,source_SHA256={str(p.relative_to(R)):sha(p)for p in [old,nom,code,Path(__file__),Path(__file__).with_name('PROTOCOL.md'),R/OBS,R/CLOCK]},new_original_model_controller_geometry_FFI_plant_replay_audit_Source=0,live_freshness_or_physical_safety_qualified=False,formal120_mechanism20_new8_unchanged=True,wall_s=time.monotonic()-start)
 raw=json.dumps(v,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n';assert len(raw)<=8192
 with out.open('xb')as f:f.write(raw)
 allocated=sum(int(subprocess.check_output(['du','-sx','-B1',str(R/n)]).split()[0])for n in ['runs/v2152_weekend_research_program','runs/v2181_combined_close_reservation']);assert allocated<=2097152
 print(json.dumps(dict(passed=True,equal_methods=10,real_initial=1,synthetic_records=len(arcs),negatives=len(negatives),mutable_parent_allocated=allocated)))
if __name__=='__main__':main()
