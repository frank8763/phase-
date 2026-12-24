"""Single-core event accounting. Only wall time overlapped by authorised motion is hidden."""
import math
STOP,GUARD,CAP,P=2200,100,30400,50_000_000
TICK=10_000_000
def latest_span(root,regular,predicted):
    assert root%5==regular%5==predicted%5==0
    return max(0,min(24000-regular,CAP-root-STOP-predicted))
def admission(t,span,delay,g):
    return (0<delay<STOP and g>=105 and delay+g<STOP and t+delay+g+span+STOP<=CAP)
def finish(t,previous,blocked,service):
    if not (type(t) is int and t>=0 and t%5==0 and type(service) is int and service>0):raise ValueError('invalid service')
    return max(t*TICK,previous,blocked*TICK)+service
def validate_packet(packet,t):
    if type(packet['native_tick']) is not int or t%5 or packet['native_tick']!=t or not math.isclose(packet['time'],t*.01,rel_tol=0.,abs_tol=1.e-8):
        raise ValueError('missing, stale or out-of-order observation')
def verify_snapshot(last,root,current):
    if last!=root or root!=current:raise ValueError('snapshot not current')
def grid(seconds):
    return 5*math.ceil(20*seconds)
def schedule_cost(current,station,util,local):
    # Forecast only. Final trigger ALWAYS uses the measured, charged costs.
    extra=(3.35 if station>1.26 else (2.60 if station>=.49 else 2.10)) if local else .70
    return min(2000,grid((current+extra)*(1+util)+1.32))
def tests():
    for t in (-5,5,10,15):
        try:validate_packet(dict(native_tick=t,time=t*.01),0)
        except ValueError:pass
        else:raise AssertionError('time error accepted')
    for a in [(0,5,5),(10,5,5),(5,5,10)]:
        try:verify_snapshot(*a)
        except ValueError:pass
        else:raise AssertionError('stale bundle accepted')
    assert latest_span(27980,15000,0)==220 and latest_span(27980,15000,250)==0
    assert not admission(27980,2100,1495,105)
    assert not admission(2200,1600,2095,105) and admission(2200,1600,2090,105)
    assert admission(25000,1600,1495,105) and not admission(25005,1600,1495,105)
    assert finish(5,0,10,8)==100000008 and finish(10,100000008,0,9)==100000017
    assert finish(15,100000017,0,7)==150000007
    assert [grid(v) for v in [0,.0001,.05,.0501,21.999,22]]==[0,5,5,10,2200,2200]
    return True
if __name__=='__main__':print('K2 eligibility and queue tests',tests())
