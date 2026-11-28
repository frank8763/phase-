"""Source-bound grid arithmetic and explicit synthetic eligibility witness."""
import ast
import datetime
import hashlib
import json
import math
import os
import time
from pathlib import Path

R=Path(__file__).resolve().parents[2]
P=R/'runs/v2152_weekend_research_program'
TIMING='experiments/v1271_ew_joint_phase_validation/timed_source.py'
CLOCK='experiments/v1694_shared_observation_closure/contract.py'
CLASS='experiments/v1061_three_route_readiness/baseline_handoff.py'

def main():
    assert os.sched_getaffinity(0)=={0};begin=time.monotonic()
    paths=[R/n for n in [TIMING,CLOCK,CLASS]]
    trees=[ast.parse(p.read_text())for p in paths]
    generate=next(n for n in trees[0].body if isinstance(n,ast.FunctionDef)and n.name=='generate')
    waits=[n for n in ast.walk(generate)if isinstance(n,ast.For)and isinstance(n.target,ast.Name)and n.target.id=='wait']
    assert len(waits)==1 and ast.unparse(waits[0].iter)=='range(0, 2000, 50)'
    values=[ast.literal_eval(v)for v in waits[0].iter.args];ticks=list(range(*values));assert len(ticks)==40
    dt=next(ast.literal_eval(n.value)for n in trees[1].body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='NATIVE_DT'for t in n.targets))
    assert dt==.01
    omega_tests=[n for n in ast.walk(trees[2])if isinstance(n,ast.Compare)and ast.unparse(n).startswith("p['omega'] == 0.32")]
    assert omega_tests;omega=ast.literal_eval(omega_tests[0].comparators[0]);assert omega==.32
    early=next(n for n in generate.body if isinstance(n,ast.If)and ast.unparse(n.test)=="retained['passed']")
    assert len(early.body)==1 and isinstance(early.body[0],ast.Return)
    assert any(isinstance(n,ast.Assert)and 'ONLY_COMPLETE_NORMAL_REFUSAL_ALLOWS_TIME_WINDOWS'in ast.unparse(n)for n in generate.body)
    period=2*math.pi/omega;phases=sorted((omega*dt*t)%(2*math.pi)for t in ticks)
    gaps=[(phases[(i+1)%len(phases)]-phases[i])%(2*math.pi)for i in range(len(phases))]
    assert len(gaps)==40 and abs(sum(gaps)-2*math.pi)<1e-12
    assert abs(max(gaps)-.16)<1e-12 and abs(min(gaps)-(2*math.pi-6.24))<1e-12
    # Choose the first original interior grid gap; this is a new synthetic
    # eligibility predicate, never an original geometric/safety certificate.
    center=(phases[0]+phases[1])/2;half_width=(phases[1]-phases[0])/4
    distance=lambda x,y:abs(math.atan2(math.sin(x-y),math.cos(x-y)))
    accepted=lambda tick:distance(omega*dt*tick,center)<half_width-1e-12
    coarse_hits=[t for t in ticks if accepted(t)]
    fine_hits=[t for t in range(0,2000)if accepted(t)]
    assert not coarse_hits and 25 in fine_hits and fine_hits==list(range(13,38))
    wide_width=max(gaps)+.001
    wide_checks=[]
    for k in range(1000):
        c=2*math.pi*k/1000
        assert any(distance(q,c)<wide_width/2 for q in phases)
    assert time.monotonic()-begin<120
    result=dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        scope='ORIGINAL_WAIT_GRID_ARITHMETIC_AND_SYNTHETIC_PHASE_INTERVAL_NOT_PHYSICAL_FEASIBILITY',
        original_wait_range=values,wait_samples=40,native_dt_s=dt,public_omega_rad_s=omega,
        original_max_wait_s=ticks[-1]*dt,period_s=period,phase_step_rad=omega*dt*(ticks[1]-ticks[0]),
        max_circular_gap_rad=max(gaps),min_circular_gap_rad=min(gaps),max_circular_gap_s=max(gaps)/omega,
        sufficient_phase_interval_width_rad_strictly_greater_than=max(gaps),
        phase_only_hypothesis_required=True,all_1000_rotated_wide_synthetic_intervals_hit=True,
        synthetic_narrow_interval=dict(center_rad=center,half_width_rad=half_width,original_grid_hits=coarse_hits,
            finer_native_tick_hits=fine_hits,explicitly_not_original_geometry_or_safety_proof=True),
        original_fast_path_bypasses_time_branch=True,complete_normal_refusal_required_before_time=True,
        actual_original_feasible_phase_window_widths_unknown=True,original_failures_explained_by_grid=False,
        proposal_to_change_old_grid_or_threshold_or_retry=False,
        original_modules_functions_models_optimizer_geometry_FFI_Source_plant_replay_audit=0,
        no_navigation_or_mechanism_benefit_established=True,original120_mechanism20_new8_unchanged=True,
        input_SHA256={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in paths},
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),wall_s=time.monotonic()-begin)
    raw=json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n';assert len(raw)<=8192
    out=P/'TIME_GRID_IDENTIFIABILITY.json';assert not out.exists()
    with out.open('xb')as f:f.write(raw)
    print(json.dumps(dict(samples=40,max_gap_s=max(gaps)/omega,narrow_coarse_hits=0,narrow_native_hits=len(fine_hits),wide_synthetic_checks=1000,original_execution=0,bytes=len(raw))))

if __name__=='__main__':main()
