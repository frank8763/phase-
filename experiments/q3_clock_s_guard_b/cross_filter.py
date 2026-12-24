"""A selection preference shared by both arms. It grants no motion authority."""
import math
ACTION_FLOOR_M=0.005
MAX_ADMITTED_CROSSINGS=6

def retain(c):
    assert c['kind'] in ('cross','align','shorten')
    s=c['segment']
    a=s['margins']['action']['dynamic']
    return bool(c['admissible'] and s['stress']['allow'] and math.isfinite(a) and a>=ACTION_FLOOR_M)

def tests():
    # A failed filter must not create an ordinary fallback. Exercise both
    # endpoints of the comparison and both derived motion types.
    for k in ('cross','align','shorten'):
        for nominal,stress,a,wanted in [
           (True,True,math.nextafter(.005,0.),False),(True,True,.005,True),
           (True,True,.00501,True),(False,True,.021,False),(True,False,.021,False),
           (True,True,float('nan'),False)]:
            c=dict(kind=k,admissible=nominal,segment=dict(stress=dict(allow=stress),margins=dict(action=dict(dynamic=a))))
            assert retain(c)==wanted
    return True
