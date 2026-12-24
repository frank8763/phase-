"""Independent geometry and output arithmetic on CPU6; no model imports."""
import gzip
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];OUT=ROOT/'runs'/HERE.name
FLOOR=.24353421020226934
def read(p):return json.loads(p.read_bytes())
def h(p):return sha256(p.read_bytes()).hexdigest()
def arrayhash(a):return sha256(np.ascontiguousarray(a,dtype='<f8').tobytes()).hexdigest()

def box_distance(poses,low,high):
    """Signed separation on overlap, Euclidean polygon distance otherwise."""
    angle=poses[:,2];c=np.cos(angle);s=np.sin(angle)
    mid=(low+high)/2;half=(high-low)/2;dx=mid[:,0]-poses[:,0];dy=mid[:,1]-poses[:,1]
    sep=np.maximum.reduce([abs(dx)-half[:,0]-.44*abs(c)-.375*abs(s),
       abs(dy)-half[:,1]-.44*abs(s)-.375*abs(c),
       abs(dx*c+dy*s)-.44-half[:,0]*abs(c)-half[:,1]*abs(s),
       abs(-dx*s+dy*c)-.375-half[:,0]*abs(s)-half[:,1]*abs(c)])
    distances=[]
    for a,b in [(-1,-1),(-1,1),(1,1),(1,-1)]:
        ego=poses[:,:2]+np.column_stack((.44*a*c-.375*b*s,.44*a*s+.375*b*c))
        distances.append(np.linalg.norm(np.maximum(0,np.maximum(low-ego,ego-high)),axis=1))
        point=mid+half*np.array([a,b]);delta=point-poses[:,:2]
        local=np.column_stack((delta[:,0]*c+delta[:,1]*s,-delta[:,0]*s+delta[:,1]*c))
        distances.append(np.linalg.norm(np.maximum(0,np.abs(local)-np.array([.44,.375])),axis=1))
    return np.where(sep<=0,sep,np.minimum.reduce(distances))

def static_distance(poses,public):
    c=np.cos(poses[:,2]);s=np.sin(poses[:,2]);ex=.44*abs(c)+.375*abs(s);ey=.44*abs(s)+.375*abs(c)
    v=np.minimum(5-abs(poses[:,0])-ex,5-abs(poses[:,1])-ey)
    for x,y,rx,ry in public['known']['known_rectangles']:
        low=np.broadcast_to([x-rx,y-ry],(len(poses),2));high=np.broadcast_to([x+rx,y+ry],(len(poses),2))
        v=np.minimum(v,box_distance(poses,low,high))
    for x,y,r in public['known']['known_circles']:
        dx=x-poses[:,0];dy=y-poses[:,1];u=abs(dx*c+dy*s)-.44;w=abs(-dx*s+dy*c)-.375
        d=np.where(np.maximum(u,w)<=0,np.maximum(u,w),np.hypot(np.maximum(0,u),np.maximum(0,w)))-r
        v=np.minimum(v,d)
    return v

def main():
    assert os.sched_getaffinity(0)=={6};assert (ROOT/'REVIEW_PENDING').exists()
    freeze=read(OUT/'SOURCE_FREEZE_V2.json')
    for n,v in freeze['files'].items():assert h(ROOT/n)==v,n
    gate=read(OUT/'ENTRY_EXIT_V2.json');assert gate['returncode']==0 and gate['review_restored']
    window=read(OUT/'WINDOW.json');assert (OUT/'ENTRY_EXIT_V2.json').stat().st_mtime<=window['deadline']
    build=read(OUT/'BUILD_V2.json');assert h(OUT/'FORECAST_SEARCH_V2.so')==build['binary_sha256']
    qual=read(OUT/'QUALIFICATION_V2.json');assert qual['passed']
    report=read(OUT/'RESULT.json');assert report['native_calls']==16 and report['physical_steps']==0
    rows=[];max_static_error=0.;max_dynamic_error=0.;checked=0
    for rec in report['results']:
        key=rec['root']+'_'+rec['mode'];assert rec==read(OUT/(key+'_RESULT.json'))
        with gzip.open(OUT/(rec['root']+'_INPUT.json.gz'),'rt') as f:data=json.load(f)
        req=data['request'];goal=req['route']['goal_xy'];rootdistance=math.dist(req['origin']['body'][:2],goal)
        with np.load(OUT/(rec['root']+'_FORECAST.npz'),allow_pickle=False) as f:lo=f['low'];hi=f['high']
        assert [arrayhash(lo),arrayhash(hi)]==rec['forecast_hashes']
        witness=OUT/(key+'_WITNESS.npz');assert h(witness)==rec['witness_sha256']
        with np.load(witness,allow_pickle=False) as f:z={k:f[k] for k in f.files}
        proofs={'hold':rec['standalone_stop']}
        if rec['original_candidate_proof'] is not None:proofs['original']=rec['original_candidate_proof']
        for case in rec['certificates']:proofs['candidate_'+str(case['motion_ticks'])]=case['proof']
        for name,proof in proofs.items():
            poses=z[name+'_poses'];commands=z[name+'_commands'];n=len(poses)
            assert n==len(commands)+1 and np.array_equal(poses[0],np.array(req['origin']['body'][:3]))
            assert proof['native']==req['origin']['native_tick'] and proof['predicted_steps']==len(commands)
            assert arrayhash(poses)==proof['poses_sha256']
            assert np.array_equal(commands[-2200:],np.zeros((2200,2)))
            expected_dyn=box_distance(poses,lo[:n],hi[:n])-qual['actor_padding_m']
            expected_static=static_distance(poses,req['public'])-qual['static_padding_m']
            de=float(np.max(abs(expected_dyn-z[name+'_dynamic_gaps'])));se=float(np.max(abs(expected_static-z[name+'_static_gaps'])))
            max_dynamic_error=max(max_dynamic_error,de);max_static_error=max(max_static_error,se)
            assert de<1e-9 and se<1e-9,(key,name,de,se)
            assert abs(proof['actor_lower_m']-float(expected_dyn.min()))<1e-9
            assert abs(proof['static_lower_m']-float(expected_static.min()))<1e-9
            expected_admitted=bool(proof['legal'] and proof['gear_sign_valid'] and proof['stopped'] and expected_dyn.min()>=FLOOR and expected_static.min()>=FLOOR)
            assert proof['admitted']==expected_admitted
            checked+=n
        immediate=math.dist(z['hold_poses'][-1,:2],goal)
        original=math.dist(z['original_poses'][-1,:2],goal) if 'original_poses' in z else immediate
        selected=None
        for case in rec['certificates']:
            n=case['motion_ticks'];name='candidate_'+str(n);poses=z[name+'_poses'];gaps=z[name+'_dynamic_gaps'];static=z[name+'_static_gaps']
            d=math.dist(poses[-1,:2],goal)
            for field,want in [('progress_m',rootdistance-d),('extra_progress_over_stop_m',immediate-d),('extra_progress_over_original_m',original-d),
               ('actor_motion_min_m',float(gaps[:n+1].min())),('actor_brake_min_m',float(gaps[n:].min())),('actor_deficit_m',max(0,FLOOR-float(gaps.min())))]:
                assert abs(case[field]-want)<1e-10,(key,field)
            indices=np.flatnonzero(gaps<FLOOR);assert case['first_actor_failure_offset']==(int(indices[0]) if len(indices) else None)
            if case['proof']['admitted'] and case['progress_m']>=.005 and selected is None:selected=case
        assert rec['selected_ticks']==(selected['motion_ticks'] if selected else None)
        go=bool(selected and selected['motion_ticks']>=80 and selected['extra_progress_over_stop_m']>=.05 and selected['extra_progress_over_original_m']>=.05)
        assert rec['go_to_measured_preparation']==go
        proposal=read(OUT/(key+'_PROPOSAL.json'));assert proposal['reply']==rec['proposal']
        commands=proposal['commands'];expected=[];elapsed=0
        for action,n,end in rec['proposal']['actions']:
            assert 0<=action<5 and n==125 and end==elapsed+n;elapsed=end
            target=np.linspace(-math.atan(.6/1.32),math.atan(.6/1.32),5)[action]
            expected.extend([[.08,.08*math.tan(target)/.6]]*n)
        assert np.array_equal(np.array(commands),np.array(expected)) and elapsed<=2100
        for case in rec['certificates']:
            n=case['motion_ticks'];assert np.array_equal(z['candidate_'+str(n)+'_commands'][:n],np.array(commands)[:n])
        budget=read(OUT/(key+'_BUDGET.json'));assert budget['parent_elapsed_s']<60
        rows.append(dict(root=rec['root'],mode=rec['mode'],tick=rec['tick'],proposal_code=rec['proposal']['code'],expanded=rec['proposal']['expanded'],
          native_dynamic_rejections=rec['proposal']['dynamic_failed_evaluations'],selected_ticks=rec['selected_ticks'],
          extra_over_stop_m=selected['extra_progress_over_stop_m'] if selected else None,extra_over_original_m=selected['extra_progress_over_original_m'] if selected else None,
          actor_min_m=selected['proof']['actor_lower_m'] if selected else None,go_to_measured_preparation=go,parent_elapsed_s=budget['parent_elapsed_s']))
    pairs=[]
    for root in [r['root'] for r in report['results'] if r['mode']=='STATIC_PROPOSAL']:
        off,on=[next(r for r in report['results'] if r['root']==root and r['mode']==m) for m in ['STATIC_PROPOSAL','FORECAST_PROPOSAL']]
        assert off['request_sha256']==on['request_sha256'] and off['forecast_hashes']==on['forecast_hashes']
        pairs.append(dict(root=root,proposal_changed=off['proposal']['actions']!=on['proposal']['actions'],
           static_selected=off['selected_ticks'],forecast_selected=on['selected_ticks'],forecast_go=on['go_to_measured_preparation']))
    result=dict(status='FORECAST_PROPOSAL_SAVED_READBACK_PASSED',rows=rows,pairs=pairs,native_calls=16,physical_steps=0,
       go_roots=[r['root'] for r in rows if r['mode']=='FORECAST_PROPOSAL' and r['go_to_measured_preparation']],
       checked_pose_rows=checked,max_dynamic_error_m=max_dynamic_error,max_static_error_m=max_static_error,
       source_freeze_sha256=h(OUT/'SOURCE_FREEZE_V2.json'),audit_source_sha256=h(Path(__file__)),binary_sha256=build['binary_sha256'],
       original_failures_preserved=True,heldout_560_rerun=False,combination_started=False)
    with (OUT/'READBACK.json').open('x') as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result))
if __name__=='__main__':main()
