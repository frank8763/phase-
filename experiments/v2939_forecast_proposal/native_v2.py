import ctypes as C
import math
from pathlib import Path
import numpy as np

ARRAY=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'runs/v2939_forecast_proposal'
MODES=('STATIC_PROPOSAL','FORECAST_PROPOSAL')

def library(path=None):
    lib=C.CDLL(str(path or OUT/'FORECAST_SEARCH_V2.so'))
    lib.expand.argtypes=[ARRAY]*4+[C.c_int]*2+[ARRAY]*6;lib.expand.restype=C.c_int
    if path is not None:return lib
    lib.forecast_contract.argtypes=[ARRAY]*3+[C.c_int]*2+[C.c_double]*2;lib.forecast_contract.restype=C.c_int
    lib.forecast_pose.argtypes=[ARRAY,C.c_int]+[ARRAY]*3+[C.c_int]*2+[C.c_double]*2;lib.forecast_pose.restype=C.c_double
    lib.search_forecast.argtypes=[ARRAY]*6+[C.c_int,ARRAY,C.c_int]+[ARRAY]*3+[C.c_int]*2+[C.c_double]*2+[
        ARRAY,ARRAY,C.c_int,C.c_double,C.c_double,C.c_int,ARRAY,C.POINTER(C.c_int),ARRAY]
    lib.search_forecast.restype=C.c_int
    return lib

def expand(lib,state,memory,targets,speeds,steps,limits,rates,params):
    nt=len(targets);ss=np.zeros((nt,steps,8));uu=np.zeros((nt,steps,4));mm=np.zeros((nt,5))
    code=lib.expand(state,memory,np.ascontiguousarray(targets,dtype=float),np.ascontiguousarray(speeds,dtype=float),
       nt,steps,limits,rates,params,ss,uu,mm)
    if code:raise ValueError('Expansion code '+str(code))
    return ss,uu,mm

def inputs(fixed,req):
    origin=req['origin'];i=fixed.rpccr_pose.initial(origin);i['state'][4]=origin['lateral_m_s']
    import rpccr_planner
    p=rpccr_planner.PARAMETERS
    params=np.array([p['gain_a'],p['steering_rate_b'],*p['steering_discrete'],*p['speed_discrete'],*p['lateral_discrete'],p['curvature_speed_coefficient']])
    return (np.ascontiguousarray(i['state'],dtype=float),np.r_[i['last_ctrl'],i['integral']],
       np.array(req['public']['limits']),np.array(req['public']['slew_per_second']),params)

def propose(lib,req,bounds,mode,model,actor_padding,static_padding):
    assert mode in MODES
    lo,hi=(np.ascontiguousarray(x,dtype=float) for x in bounds);times=np.arange(4301,dtype=float)*.01
    enabled=int(mode=='FORECAST_PROPOSAL')
    if lib.forecast_contract(times,lo,hi,len(times),enabled,actor_padding,static_padding):raise ValueError('Native ABI rejected forecast')
    route=np.array(req['route']['path'],dtype=float)
    route[:,:2]+=.30*np.column_stack((np.cos(route[:,2]),np.sin(route[:,2])))
    public=req['public'];rect=np.array(public['known']['known_rectangles'],dtype=float);circ=np.array(public['known']['known_circles'],dtype=float)
    actions=np.zeros((1000,3));stats=np.zeros(7);count=C.c_int()
    code=lib.search_forecast(*model,rect,len(rect),circ,len(circ),times,lo,hi,len(times),enabled,actor_padding,static_padding,
        np.array(req['route']['goal_xy']),route,len(route),req['route']['goal_yaw'],35.,300000,actions,C.byref(count),stats)
    assert 0<=count.value<=1000
    rows=actions[:count.value].astype(int).tolist();commands=[];elapsed=0
    for action,n,end in rows:
        assert 0<=action<5 and n==125 and end==elapsed+n
        target=np.linspace(-math.atan(.6/1.32),math.atan(.6/1.32),5)[action]
        commands.extend([[.08,.08*math.tan(target)/.60]]*n);elapsed=end
    assert elapsed<=2100
    return dict(code=code,actions=rows,expanded=int(stats[0]),elapsed_s=float(stats[1]),closest_m=float(stats[2]),
        generated=int(stats[3]),rejected_edges=int(stats[4]),dynamic_failed_evaluations=int(stats[5]),static_failed_evaluations=int(stats[6])),np.array(commands,dtype=float).reshape(-1,2)
