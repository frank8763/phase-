"""Hold the real vertical reference fixed and remove only axis memory."""
from dispatch import EXP,load

mover=load(EXP/"v2551_vertical_common_full_stop_departure/run.py","phase_v2551_vertical_reference")
original=mover.modules


def modules():
    driver,dense,fixed,geometry=original()
    dense.ref.GATES=dict(dense.ref.GATES)
    dense.ref.GATES["RP-CCR-AXIS"]=dense.ref.GATES["AXIS-ABLATION"]
    return driver,dense,fixed,geometry


mover.modules=modules
