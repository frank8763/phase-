"""Use the original periodic history hull for an actor with fixed world x."""
import numpy as np


def to_shared(lo, hi):
    return np.stack((lo[..., 1], -hi[..., 0]), axis=-1), np.stack((hi[..., 1], -lo[..., 0]), axis=-1)


def to_world(lo, hi):
    return np.stack((-hi[..., 1], lo[..., 0]), axis=-1), np.stack((-lo[..., 1], hi[..., 0]), axis=-1)


class FixedXAxisGate:
    def __init__(self, factory, public):
        self.axis_gate = factory(public)

    def observe(self, packet):
        self.axis_gate.observe(packet)

    def bundle(self):
        tube = self.axis_gate.bundle()
        if tube is None:
            return None
        lo, hi = to_shared(tube["lo"], tube["hi"])
        return {**tube, "lo": lo, "hi": hi}


def configure_strip(shared, strip):
    shared.PUBLIC_LOW, shared.PUBLIC_HIGH = to_shared(np.asarray(strip["lo_xy"]), np.asarray(strip["hi_xy"]))


def world_hulls(shared, actor, history, clock, ages, periodic, union):
    boxes = shared.hull(actor, history, clock, ages, periodic, union)
    return {key: None if bounds is None else to_world(*bounds) for key, bounds in boxes.items()}
