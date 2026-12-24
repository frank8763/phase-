"""Recompute and authenticate each applied commitment. Terminal brake uses the live authority."""
from pathlib import Path
import os,sys,json,math,hashlib
import numpy as np
here=Path(__file__).resolve().parent
root=here.parents[1]
out=root/'runs'/here.name
src=root/'runs/q3_transit_fresh'
sys.path.insert(0,str(here))
from audit import entry, yaw
from experiments.v2855_confirmation_offline_runtime_adapters.budget import PREDICTION_FLOOR_M as F
R=math.hypot(.44,.375)
def read(p):return json.loads(p.read_bytes())
h=read(src/'HASHES.json')
def authenticated(p):
    assert hashlib.sha256(p.read_bytes()).hexdigest()==h[str(p.relative_to(root))]
    return p
runner,_,fixed,policy=entry.contracts()
def audit(case,arm):
    d=src/(case+'_'+arm)/'drive'
    ev=list(map(json.loads,authenticated(d/'DECISIONS.jsonl').read_text().splitlines()))
    v=d/'vehicle'
    public=runner.worker.public_setup(read(authenticated(v/'SETUP.json')))
    roots={e['origin']['native_tick']:e['origin'] for e in ev if e['kind']=='measured_root'}
    with np.load(authenticated(v/'NATIVE_TRACE.npz')) as tr:q=tr['qpos']
    commands=np.array([z[1:3] for z in read(authenticated(v/'BODY_COMMANDS.json'))])
    assert len(q)==len(commands)==ev[-1]['vehicle_steps']
    actual=np.column_stack([q[:,:2],[yaw(z) for z in q]])
    seg=[]; certified=[];record=np.zeros(len(q),dtype=int);err=np.full(len(q),np.nan)
    def verify(beg,applied,proof,mode):
        nonlocal last
        stop=proof['predicted_steps']-applied
        assert stop==2200 and proof['admitted']
        u=np.vstack((commands[beg:beg+applied],np.zeros((stop,2))))
        test,poses=entry.certify(runner,fixed,policy,public,roots[beg],u)
        assert all(test[k]==proof[k] for k in ('controls_sha256','poses_sha256','static_lower_m','predicted_steps','native'))
        assert min(proof['static_lower_m'],proof['actor_lower_m'])>=F
        assert len(poses)==len(u)+1
        last=(beg,applied,poses,proof)
        certified.append(dict(root=beg,kind=mode,hash=proof['poses_sha256'],length=len(u)))
    def log(begin,end,typ):
        root_tick,applied,poses,proof=last
        sl=slice(begin,end)
        ref=poses[begin-root_tick+1:end-root_tick+1,:3]
        assert len(ref)==end-begin>0 and np.all(record[sl]==0)
        dp=np.linalg.norm(ref[:,:2]-actual[sl,:2],axis=1)
        da=np.abs((ref[:,2]-actual[sl,2]+np.pi)%(2*np.pi)-np.pi)
        b=dp+2*R*np.sin(.5*da)
        err[sl]=b;record[sl]=1
        seg.append(dict(begin=begin,end=end,authority=root_tick,kind=typ,maximum=float(max(b)),peak_tick=int(begin+1+b.argmax()),above=int(sum(b>F-.15)),max_dp=float(dp.max()),max_abs_yaw=float(da.max())))
    last=None
    for e in ev:
        if e.get('mode')=='prefix':
            verify(0,2200,e['result']['proof'],'prefix'); log(0,2200,'prefix')
        if e['kind'] in ('motion','wait'):
            verify(e['tick'],e['end_tick']-e['tick'],e['proof'],e['kind']);log(e['tick'],e['end_tick'],e['kind'])
        if e['kind']=='standalone' and e['tick']==len(q)-2200 and e['proof']['admitted']:
            verify(e['tick'],0,e['proof'],'hold')
    assert last[0]+last[1]==len(q)-2200 and np.all(commands[-2200:]==0.)
    log(len(q)-2200,len(q),'brake_fresh' if last[1]==0 else 'brake_retained')
    assert np.all(record==1) and np.all(np.isfinite(err))
    return dict(case=case,arm=arm,ticks=len(q),segments=seg,proofs=certified,maximum=float(err.max()),above=int(sum(err>F-.15))),err
summary=[];arrays={}
for row in read(here/'cases.json'):
    for a in ('full','shooting'):
        key=row['case']+'_'+a
        item,arr=audit(row['case'],a);summary.append(item);arrays[key]=arr
        print(key,item['ticks'],item['maximum'],item['above'],flush=True)
assert len(summary)==128 and sum(v['ticks'] for v in summary)==1629540
with (out/'POSE_AUDIT.json').open('x') as f:json.dump(summary,f,allow_nan=False)
with (out/'B_K.npz').open('xb') as f:np.savez_compressed(f,**arrays)
