#!/usr/bin/env python3
"""RP-CCR public simulation. Replay fixed commands or replan from the same reset.
The two paths share a plant. No recorded control, endpoint or future scan is supplied to a planner.
"""
from __future__ import annotations
import os, sys, math, json, argparse, hashlib, tempfile, subprocess, zipfile
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parent
RECORDS=ROOT/'records'
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','LP_NUM_THREADS'):
    os.environ[name]='1'
os.environ.update(PHASE_REPO=str(ROOT),MUJOCO_GL='osmesa',PYOPENGL_PLATFORM='osmesa',PYTHONDONTWRITEBYTECODE='1')
if not __debug__:raise RuntimeError('Run without -O. Assertions are required.')
import numpy as np
import mujoco as mj
sys.path[:0]=[str(ROOT/'experiments/v855_renewal_worker'),str(ROOT/'runtime/mk-mini/training/phase14_lidar_depth_nav/envs')]
from experiments.v856_nav2_foundation.vehicle_control import Adapter
from experiments.v855_renewal_worker.self_geometry import SelfGeometry,containment_margin
from experiments.v855_renewal_worker.exact_footprint import pose_values
from experiments.v733_early_low_translation_scan.sensor_model import corrupt
from phase14_sensor_utils import get_lidar_features
from experiments.v2860_confirmation_g2_first_probe.plant import packet
from experiments.v2855_confirmation_offline_runtime_adapters.scene import actor_position
SERIES={'N':'q3_transit_fresh','F':'q3_review_shift','NG':'q3_n_whole_guard','NF':'q3_nf_guard_sensitivity',
        'R05':'q3_review5_components','S05':'q3_review_matched','S':'q3_clock_s_guard_b','S2':'q3_clock_s2_exit',
        'J':'q3_r5c_fresh_j','Jb':'q3_r5c_fresh_jb','G':'q3_r4c_fresh','Gr':'q3_r4c_remainder'}
def digest(buf):return hashlib.sha256(buf).hexdigest()
def model(ident):
    with tempfile.TemporaryDirectory() as tmp,zipfile.ZipFile(RECORDS/'models.zip') as z:
        base=Path(tmp)/'base.mjb';base.write_bytes(z.read('base.mjb'))
        raw=base.read_bytes()
        if digest(raw)!=ident:
            raw=subprocess.check_output(['zstd','-q','-d','-c','--patch-from='+str(base)],input=z.read(ident+'.zst'),stderr=subprocess.PIPE)
        assert digest(raw)==ident,'model integrity failure'
        path=Path(tmp)/'scene.mjb';path.write_bytes(raw)
        return mj.MjModel.from_binary_path(str(path))
def read_case(group,key):
    if group=='Z':
        with zipfile.ZipFile(ROOT/'legacy/Z.zip')as z:
            row=json.loads(z.read(key+'.json'))
            return row,json.loads(z.read('tasks/'+row['task']+'.json'))
    if not group.startswith('q3_')or not group.replace('_','').isalnum():raise ValueError(group)
    with zipfile.ZipFile(RECORDS/(group+'.zip'))as z:
        row=json.loads(z.read(key+'.json'))
        task=json.loads(z.read('tasks/'+row['task']+'.json'))
    return row,task
class Plant:
    def __init__(self,setup,initial,check=True):
        self.s=setup;self.known=setup['known'];self.actor=setup['actor'];self.count=0
        self.m=model(setup['model_sha256']);self.d=mj.MjData(self.m)
        spec=mj.mjtState.mjSTATE_INTEGRATION
        assert mj.mj_stateSize(self.m,spec)==len(initial)and self.m.opt.timestep==.01
        mj.mj_setState(self.m,self.d,np.asarray(initial,dtype=np.float64),spec)
        mj.mj_forward(self.m,self.d)
        self.adapter=Adapter(self.m,mj);self.sensor_rows=[];self.geom=SelfGeometry(self.m,mj)
        self.check=check;self.rows=[];self.minimum=math.inf;self.controls=[]
        self.rectangles=np.asarray(self.known['known_rectangles']);self._monitor()
    def body(self):
        q=self.d.qpos;yaw=math.atan2(2*(q[3]*q[6]+q[4]*q[5]),1-2*(q[5]**2+q[6]**2))
        v=float(self.d.qvel[0]*math.cos(yaw)+self.d.qvel[1]*math.sin(yaw))
        return float(q[0]),float(q[1]),yaw,v,float(self.d.qvel[5])
    def circles(self):
        return [*self.known['known_circles'],[*actor_position(self.actor,float(self.d.time)),self.actor['radius_m']]]
    def scan(self):
        if self.sensor_rows and self.sensor_rows[-1]['native_tick']==self.count:return self.sensor_rows[-1]
        pkt=packet(self.s['noise'],dict(self.known,known_circles=self.circles()),self.count,float(self.d.time),self.body(),get_lidar_features,corrupt)
        self.sensor_rows.append(pkt);return pkt
    def _monitor(self):
        mj.mj_kinematics(self.m,self.d);mj.mj_collision(self.m,self.d)
        if not self.check:return
        box=self.geom.actual(self.m,self.d)
        field=SimpleNamespace(half=(box[2:]-box[:2])/2,center_local=(box[2:]+box[:2])/2,rectangles=self.rectangles,circles=np.asarray(self.circles()),sensor_points=[],sensor_extra=0.,config=SimpleNamespace(lower=-5.,upper=5.))
        gap=float(pose_values(field,[self.body()[:3]])[0])
        margin=float(containment_margin(box,[-.44,-.375,.44,.375]))
        self.minimum=min(self.minimum,gap)
        if gap<.15-1e-8 or margin< -1e-10:raise RuntimeError(f'clearance or geometry limit at {self.count}: {gap=}, {margin=}')
        return gap,margin
    def step(self,v,w,stale=False):
        _,_,_,mv,mw=self.body();ctrl=self.adapter.compute(v,w,mv,mw,stale)
        self.d.ctrl[self.adapter.commands.ids]=ctrl
        mj.mj_step(self.m,self.d);self.count+=1
        i=self.actor['mocap_id'];self.d.mocap_pos[i]=[*actor_position(self.actor,float(self.d.time)),0.]
        self.d.mocap_quat[i]=[1.,0.,0.,0.]
        values=self._monitor()
        p={k:getattr(self.d,k).copy() for k in ('qpos','qvel','ctrl','mocap_pos','mocap_quat')}
        p['time']=float(self.d.time)
        if values is not None:p['clearance'],p['self_margin']=values
        self.rows.append(p);self.controls.append((v,w))
    def arrays(self):
        return {k:np.asarray([v[k]for v in self.rows])for k in self.rows[0]}
def replay(row,fast):
    vehicle=Plant(row['setup'],row['initial'],not fast)
    for n,v,w,stale in row['controls']:
        for _ in range(n):vehicle.step(v,w,bool(stale))
    assert vehicle.count==row['native_steps']
    arr=vehicle.arrays()
    checks={k:digest(a.tobytes('C'))==row['original_array_sha256'][k]for k,a in arr.items()}
    print(json.dumps(dict(mode='replay',key=row['key'],ticks=vehicle.count,source_status=row['status'],bitwise=checks,minimum_m=None if fast else vehicle.minimum)),flush=True)
    if not all(checks.values()):raise RuntimeError('replay differs from the reference arrays')
    return arr
def solve(group,key,setup,initial,task,tmp):
    if group not in SERIES.values():raise ValueError('Closed-loop source not provided for this historical batch')
    if not hasattr(os,'sched_getaffinity'):raise OSError('The planner requires a Linux CPU affinity mask.')
    core=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{core})
    os.environ['PHASE_ARM_CPU']=str(core)
    folder=ROOT/'experiments'/group
    arm=key[7:];live=arm.startswith('live_')
    os.environ.update(PHASE_RECOURSE='fixed',PHASE_LOCAL_ARM='full',PHASE_FORECAST_ARM='full',PHASE_PROPOSAL_ARM=arm.removeprefix('live_'))
    if live:os.environ['PHASE_CLOCK']='live'
    if group==SERIES['J']:
        if arm!='shooting':
            raise ValueError('The original J RP-CCR run was technically censored. Use Jb for the corrected attempt.')
        # The eight valid J shooting cases used these same, byte-identical decision files.
        folder=ROOT/'experiments'/SERIES['Jb']
    if group in [SERIES[x]for x in ('J','Jb','G','Gr')]:os.environ.update(Q3_REENTRY_ARM='tail',Q3_GROUP='reverse')
    if group==SERIES['NF']:os.environ['Q3_COMPONENT']='all05' if key.startswith('N')and arm=='full'else 'normal'
    if group==SERIES['R05']:
        os.environ.update(Q3_COMPONENT=arm,PHASE_PROPOSAL_ARM='shooting' if arm=='lagS' else 'full',PHASE_FORECAST_ARM='periodic' if arm=='wide' else 'full')
    sys.path[:0]=[str(folder),str(ROOT/'experiments/v3323_local_margin')]
    import drive as runner
    assert Path(runner.__file__).resolve()==folder/'drive.py'
    ctx=runner.arm.entry.contracts();common,driver,fixed,policy=ctx
    plant=Plant(setup,initial,True)
    public=common.worker.public_setup(setup);assert 'actor' not in public and 'noise' not in public
    def emit(r):
        if r['kind']in ('standalone','terminal'):print(r['kind'],r.get('tick'),r.get('classification',''),flush=True)
    with runner.MeasuredBackend(plant,public,fixed,task,task['method'],tmp,{},emit) as planner:
        planner.query_policy=False;planner.enabled=False;planner.setup_forecast(ctx)
        outcome=runner.execute(planner,task,task['method'],True,emit)
    x,y,a,*_=plant.body()
    outcome.update(terminal_distance_m=math.dist((x,y),task['goal_xy']),heading_error_rad=abs(math.remainder(a-task['goal_yaw'],math.tau)),terminal_speed_m_s=float(np.linalg.norm(plant.d.qvel[:2])),min_clearance_m=plant.minimum)
    print(json.dumps(outcome,ensure_ascii=False),flush=True)
    if outcome.get('classification')=='technical_censor':raise RuntimeError('Solver did not finish. See the termination message.')
    return plant.arrays()
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode',choices=['replay','solve'])
    ap.add_argument('batch',help='N F NG NF R05 S05 S S2 G Gr J Jb, Z (replay), or archive basename for replay')
    ap.add_argument('key',help='Example: N101_A_full or N101_A_shooting')
    ap.add_argument('--fast',action='store_true',help='Replay only. Omit recomputing the two footprint margins.')
    ap.add_argument('--output',type=Path,help='Nonexistent .npz for reconstructed arrays')
    a=ap.parse_args();group=SERIES.get(a.batch,a.batch)
    if a.output and a.output.exists():ap.error('Output already exists')
    if a.mode=='solve' and a.fast:ap.error('--fast only applies to recorded control replay')
    row,task=read_case(group,a.key)
    if a.mode=='replay':arrays=replay(row,a.fast)
    else:
        with tempfile.TemporaryDirectory(dir=ROOT/'runs')as tmp:
            arrays=solve(group,a.key,row['setup'],row['initial'],task,Path(tmp))
            print('Original physical arrays match:',{k:digest(v.tobytes())==row['original_array_sha256'][k]for k,v in arrays.items()})
    if a.output:
        with a.output.open('xb')as f:np.savez_compressed(f,**arrays)
if __name__=='__main__':main()
