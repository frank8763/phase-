"""Evaluate the existing fixed-axis tracker in coordinates aligned with motion."""
import numpy as np


def rotate_xy(x,y):
    return [-y,x]


def rotate_setup(setup):
    known=setup["known"]
    rectangles=[[-y,x,hy,hx] for x,y,hx,hy in known["known_rectangles"]]
    circles=[[-y,x,r] for x,y,r in known["known_circles"]]
    return {**setup,"known":{**known,"known_rectangles":rectangles,"known_circles":circles}}


def rotate_packet(packet):
    return {**packet,"xy":rotate_xy(*packet["xy"]),"yaw":float(packet["yaw"]+np.pi/2)}


def world_tube(forecast):
    if forecast is None:
        return None
    lo,hi=forecast["lo"],forecast["hi"]
    return {**forecast,"lo":np.stack((lo[:,:,1],-hi[:,:,0]),axis=2),
            "hi":np.stack((hi[:,:,1],-lo[:,:,0]),axis=2)}


class HorizontalGate:
    def __init__(self,factory,public):
        self.axis_gate=factory(rotate_setup(public))
        self.footprint=self.axis_gate.footprint

    def observe(self,packet):
        self.axis_gate.observe(rotate_packet(packet))

    def bundle(self):
        return world_tube(self.axis_gate.bundle())
