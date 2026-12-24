"""One sequential observer shared by both arms. No uncharged planner overlap."""
from pathlib import Path
import os,sys,math,json,time,subprocess,hashlib
import numpy as np
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path[:0]=[str(HERE),str(ROOT),str(HERE.parent/'v3323_local_margin'),str(HERE.parent/'v2860_confirmation_g2_first_probe')]
from experiments.v2897_confirmation_g3_d101_dynamic_first.check import MeasuredBackend as Parent
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2855_confirmation_offline_runtime_adapters.tracking import CausalTracker
from experiments.v2870_confirmation_g2_dynamic_inputs.forecast import dynamic_proof,public_bounds,family_prior
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget
from k2_envelope import snapshot
from schedule import finish,validate_packet,verify_snapshot,TICK,P

def digest(a):return hashlib.sha256(np.ascontiguousarray(a,dtype='<f8').tobytes()).hexdigest()
class RecoveryBackend(Parent):
    def setup_forecast(self,ctx):
        assert not self.query_policy and not self.enabled
        self.ctx=ctx
        self.family=family_prior(self.public)['family']
        maker=ctx[0].committed.reference.modules()[1].ref.GATES['RP-CCR-AXIS']
        self.track=CausalTracker(maker,self.public,self.family)
        self.n=0;self.sum_ns=0;self.finish_ns=0;self.debt=0.
        self.forecast_at_root=None
    def advance_stream(self,commands,blocked=False,ending_busy=0):
        # Simulation time and sensor time are distinct from the expense of computing the plant.
        assert len(commands)%5==0 and len(commands)>0
        t0=self.vehicle.count
        till=t0+len(commands) if blocked else t0+ending_busy
        assert 0<=ending_busy<=len(commands) and not (ending_busy and blocked)
        assert not blocked or self.finish_ns<=till*TICK
        times=[]
        def observe():
            st=time.monotonic_ns()
            pkt=self.vehicle.sensor_rows[self.n]
            t=5*self.n
            assert self.vehicle.count==t
            validate_packet(pkt,t)
            self.track.observe(pkt)
            self.n+=1
            dt=time.monotonic_ns()-st
            self.finish_ns=finish(t,self.finish_ns,till,dt)
            self.sum_ns+=dt;times.append(dt)
        if not self.n:
            assert t0==0 and self.vehicle.sensor_rows
            observe()
        assert self.track.previous_tick==t0
        for j in range(0,len(commands),5):
            entry.advance(self.vehicle,commands[j:j+5])
            observe()
        assert self.n==len(self.vehicle.sensor_rows) and self.vehicle.count==t0+len(commands)
        self.debt=(self.finish_ns-self.vehicle.count*TICK)*1e-9
        assert self.debt>0
        self.emit(dict(kind='observer_run',tick=t0,end=self.vehicle.count,blocked=blocked,busy_until=till,service_ns=times,
            finish_ns=self.finish_ns,queued_s=self.debt,count=self.n))
    def begin(self,start,regular):
        self.start_ns=start
        self.initial_debt=self.debt
        self.regular=regular
        self.last_candidate=None
    def causal_window(self,origin,mode):
        if mode=='prefix':return None
        begin=time.monotonic()
        verify_snapshot(self.track.previous_tick,origin['native_tick'],self.vehicle.sensor_rows[-1]['native_tick'])
        if mode=='hold':
            assert self.n==len(self.vehicle.sensor_rows)==origin['native_tick']//5+1
            name,base,box,recent,tele=snapshot(self.ctx,self.family,self.track)
            self.forecast_at_root=dict(name=name,tick=self.track.previous_tick,
                    bounds=[a.tolist()for a in box],observations=[list(map(float,v)) for v in recent])
            self.last_snapshot=time.monotonic()-begin
            self.emit(dict(kind='k2_snapshot',tick=origin['native_tick'],mode=name,observer_debt=self.debt,
                low_sha=digest(box[0]),high_sha=digest(box[1]),seconds=self.last_snapshot,**tele))
        assert self.forecast_at_root['tick']==origin['native_tick']
        return self.forecast_at_root
    def motion_worker(self,origin,mode,budget,**args):
        begin=time.monotonic()
        window=self.causal_window(origin,mode)
        self.last_window=time.monotonic()-begin if mode=='hold' else 0.
        if mode=='candidate':
            request=dict(advice=None,window=window,mode=mode,public=self.public,origin=origin,
                   history=[self.vehicle.sensor_rows[-1]],method=self.method,dynamic=self.dynamic,
                   wall_seconds=budget.remaining(),**args)
            meta=dict(start_ns=self.start_ns,regular=self.regular,debt_s=self.initial_debt,
                    util=min(1.,self.sum_ns/(self.n*P)),snapshot_s=self.last_snapshot)
            try:
                raw=budget.worker([sys.executable,'-B',str(HERE/'worker.py')],data=entry.inputs.encode(dict(req=request,meta=meta)))
            except subprocess.CalledProcessError as e:
                raise ValueError(e.stderr.decode(errors='replace')[-4500:]) from e
            result=json.loads(raw)
            self.last_candidate=result
        else:
            assert mode in ('prefix','hold','wait')
            n=args['count']
            runner,_,fixed,policy=self.ctx
            static,poses=entry.certify(runner,fixed,policy,self.public,origin,np.zeros((n,2)))
            if mode=='prefix':
                label='public_strip';bounds=public_bounds(self.public,n)
            else:
                label=window['name'];bounds=tuple(np.asarray(a)for a in window['bounds'])
            proof=dynamic_proof(runner,policy,self.public,static,poses,bounds)
            result=dict(proof=proof,terminal_body=poses[-1].tolist(),forecast=label)
        self.emit(dict(kind='worker_result',mode=mode,tick=origin['native_tick'],result=result,budget_elapsed=60.-budget.remaining()))
        return result
