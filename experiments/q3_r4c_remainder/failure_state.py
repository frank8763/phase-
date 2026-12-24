"""Read adjacent stored states, no integration, evaluation only."""
import sys,gzip,math,json,hashlib
from pathlib import Path
from types import SimpleNamespace as NS
import numpy as np
def inspect_state(root):
    import mujoco as mj
    from experiments.v855_renewal_worker.self_geometry import SelfGeometry,containment_margin
    from experiments.v855_renewal_worker.exact_footprint import pose_values
    p=root/'runs/q3_r4c_fresh/G306_A_shooting/drive'
    d=p/'vehicle'
    read=lambda p:json.loads(p.read_bytes())
    s=read(d/'SETUP.json')
    assert hashlib.sha256((d/'scene_model.mjb').read_bytes()).hexdigest()==s['model_sha256']
    with np.load(d/'NATIVE_TRACE.npz') as z:
        q=z['qpos'][-3:];mo=z['mocap_pos'][-3:];times=z['time'][-3:];prev=z['clearance'][-2:]
        assert len(z['time'])==10047
    with np.load(d/'FAILED_NATIVE_STATE.npz') as z:
        q=np.vstack([q,z['qpos']]);mo=np.concatenate([mo,z['mocap_pos'][None]]);times=np.r_[times,float(z['time'])]
    assert np.allclose(times,np.arange(10045,10049)*.01,rtol=0,atol=1.e-8)
    with gzip.open(d/'CONTACTS.json.gz','rt') as f:contacts=json.load(f)
    assert len(contacts)==10049 and all(c[2]=='ground_support' for cs in contacts for c in cs)
    m=mj.MjModel.from_binary_path(str(d/'scene_model.mjb'))
    geom=SelfGeometry(m,mj)
    data=mj.MjData(m)
    report=[]
    for i in (1,2,3):
        variants=[]
        for src in (i-1,i):
            data.qpos[:]=q[src]
            data.mocap_pos[:]=mo[src]
            mj.mj_kinematics(m,data);mj.mj_camlight(m,data);mj.mj_fwdPosition(m,data)
            data.qpos[:]=q[i]
            box=geom.actual(m,data)
            margin=float(containment_margin(box,[-.44,-.375,.44,.375]))
            x,y,_,w,a,b,c=q[i,:7]
            yaw=math.atan2(2*(w*c+a*b),1-2*(b*b+c*c))
            field=NS(half=(box[2:]-box[:2])/2,center_local=(box[2:]+box[:2])/2,rectangles=np.asarray(s['known']['known_rectangles']),
                     circles=np.asarray(s['known']['known_circles']),sensor_points=[],sensor_extra=0.,config=NS(lower=-5.,upper=5.))
            pose=[[x,y,yaw]]
            static=float(pose_values(field,pose)[0])
            rs=field.rectangles
            field.circles=np.array([[*mo[i,0,:2],.1]]);field.rectangles=[]
            dynamic=float(pose_values(field,pose)[0])
            by=[]
            for idx,rect in enumerate(rs):
                field.rectangles=np.array([rect]);field.circles=[]
                by.append(float(pose_values(field,pose)[0]))
            variants.append(dict(geom_tick=10045+src,static=static,dynamic=dynamic,clearance=min(static,dynamic),self_margin=margin,
                          nearest_rectangle=int(np.argmin(by)),gap_to_rectangle=min(by)))
        report.append(dict(tick=10045+i,stored=(float(prev[i-1]) if i<3 else None),variants=variants))
    diff=[max(abs(r['stored']-r['variants'][j]['clearance']) for r in report[:2]) for j in (0,1)]
    best=int(np.argmin(diff))
    event=report[-1]['variants'][best]
    sel=[e['result'] for e in map(json.loads,(p/'DECISIONS.jsonl').open()) if e.get('mode')=='candidate'][-1]
    proof=sel['proof']
    tracking=next(v['segment']['tracking'] for v in sel['certificates'] if v['proof']==proof)
    result=dict(tick=10048,logged_ticks=10047,physical_steps_added=0,contacts=len(contacts),bad_contacts=0,positions=report,
        match_errors=diff,matched_variant=best,event=event,deficit_mm=1000*(.15-event['clearance']),
        selected_lower_m=[proof['static_lower_m'],proof['actor_lower_m']],tracking=tracking,reverse_requested=any(r[1]<0 for r in read(d/'BODY_COMMANDS.json')))
    print(json.dumps(result),flush=True)
    assert diff[best]<1.e-8 and event['clearance']<.15-1.e-8 and event['self_margin']>=-1.e-10
    return result
