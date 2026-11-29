raise RuntimeError("REJECTED_NOT_AUTHOR_PRIEST_NOT_A_SAFETY_OR_APPLICABILITY_TEST")
"""Finite PRIEST orientation-coupled solver checks; no plant/model/native calls."""
import json
import os
from experiments.manual_four_lane.priest_orientation import IDENTITY,solve


def main():
    if os.sched_getaffinity(0)!={0}:raise ValueError('PRIEST_SOFTWARE_CPU0_REQUIRED')
    base=dict(identity=IDENTITY,physical_authority=False,initial_state=(-4.,-2.,0.,0.),
              goal_xy=(4.,-2.),rectangles=[(-1.,1.,-1.,1.)],horizon_steps=200)
    result=solve(base)
    assert result['identity']==IDENTITY and result['physical_authority'] is False
    assert result['orientation_coupled'] and len(result['path'])==200
    blocked=dict(base,rectangles=[(-10.,10.,-10.,10.)])
    refusal=solve(blocked)
    assert refusal['passed'] is False
    print(json.dumps(dict(scope='PRIEST_ORIENTATION_COUPLED_SOFTWARE_ONLY',positive=result,
                          blocked_refusal=refusal,algorithm_starts=0,formal48=0,
                          model_native_replay_scientific_audit=0),sort_keys=True))


if __name__=='__main__':main()
