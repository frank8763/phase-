"""Shared, deterministic release contract. No simulator, clock or data import."""
import math
STOP=2200
CAP=30400
GUARD=100
def ticks(seconds):
    assert math.isfinite(seconds) and seconds>=0.
    return int(math.ceil(seconds*20.))*5
def disposition(r):
    if r['action']=='none':return r['planner_exit']
    d=r['delay']
    if d>=STOP:return 'planner_brake_exhausted'
    g=r['guard']
    if d+g>=STOP:return 'refresh_brake_exhausted'
    if r['tick']+d+g+r['duration']+STOP>CAP:return 'physical_horizon'
    if r['refresh_s']>g*.01:return 'review_deadline'
    if not r['review']['allow']:return r['review']['reason']
    return 'release'
