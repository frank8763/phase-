"""Bind the shared G3 episode to the qualified live plant and public workers."""

import os
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe"),
                str(ROOT / "experiments/v2883_confirmation_g3_mppi_session")]
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2884_confirmation_g3_episode_contract.drive import Proposal
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget, DecisionTimeout
from experiments.v2855_confirmation_offline_runtime_adapters.mppi_seed import seed_row
from client import Client


from experiments.v2897_confirmation_g3_d101_dynamic_first.check import MeasuredBackend


sys.path.insert(0,str(HERE.parent/'v3323_local_margin'))
from live_bounds import CausalTracker, from_tracker
from experiments.v2870_confirmation_g2_dynamic_inputs.forecast import family_prior

class RecoveryBackend(MeasuredBackend):
    def setup_forecast(self,ctx):
        self.ctx=ctx
        assert not self.query_policy and not self.enabled
        self.sac=None
        self.group=os.environ["Q3_GROUP"]
        self.intervention=None
        self.configure_tracker()

    def __exit__(self,*args):
        try:
            if self.sac is not None:self.sac.renderer.close()
        finally:super().__exit__(*args)

    def configure_tracker(self):
        ctx=self.ctx
        self.family=family_prior(self.public)['family']
        factory=ctx[0].committed.reference.modules()[1].ref.GATES["RP-CCR-AXIS"]
        self.track=CausalTracker(factory,self.public,self.family)
        self.packet_count=0
        self.forecast_at_root=None

    def causal_window(self,origin,mode):
        if mode=='prefix':return None
        if mode=='hold':
            for packet in self.vehicle.sensor_rows[self.packet_count:]:
                self.track.observe(packet)
                self.packet_count+=1
            name,base,bounds,n=from_tracker(self.ctx,self.family,self.track,self.method=='RP-CCR-AXIS')
            if self.method!='RP-CCR-AXIS':name='joint_'+name
            self.forecast_at_root=dict(name=name,tick=self.track.previous_tick,
                base=[a.tolist() for a in base],bounds=[a.tolist() for a in bounds],n=n,
                observations=[list(map(float,v)) for v in self.track.history if v[0]>=self.track.clock-40.])
        assert self.forecast_at_root['tick']==origin['native_tick']==self.vehicle.sensor_rows[-1]['native_tick']
        return self.forecast_at_root

    def motion_worker(self, origin, mode, budget, **args):
        window=self.causal_window(origin,mode)
        learned=None
        if mode=='candidate' and self.sac is not None:
            record=self.sac.suggest(self.vehicle,origin,budget)
            self.emit(dict(kind='advisory',record=record,enabled=self.enabled))
            if self.enabled:learned=record['mix']
        request = {"reentry":self.reentry if mode=="candidate" else "off","intervention":self.intervention if mode=="candidate" else None, "advice":learned,"window":window,"mode": mode, "public": self.public, "origin": origin,
                   "history": self.vehicle.sensor_rows, "method": self.method, "dynamic": self.dynamic,
                   "wall_seconds": budget.remaining(), **args}
        try:
            raw = budget.worker([sys.executable, "-B", str(HERE / "worker.py")], data=entry.inputs.encode(request))
            result = json.loads(raw)
        except subprocess.CalledProcessError as error:
            detail = error.stderr.decode(errors="replace")[-5000:]
            raise ValueError(f"Decision worker failed: {detail}") from error
        self.emit({"kind": "worker_result", "mode": mode, "tick": origin["native_tick"], "result": result,
                   "budget_elapsed":60.-budget.remaining()})
        return result
