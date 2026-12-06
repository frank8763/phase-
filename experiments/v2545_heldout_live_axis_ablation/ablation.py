"""Switch only the forecaster in the already frozen physical reference."""
from dispatch import EXP,load

mover=load(EXP/"v2532_heldout_dynamic_live_reference/run.py","phase_v2532_original_runner")
original=mover.modules


def modules():
    driver,dense,fixed,geometry=original()
    dense.ref.GATES=dict(dense.ref.GATES)
    dense.ref.GATES["RP-CCR-AXIS"]=dense.ref.GATES["AXIS-ABLATION"]
    return driver,dense,fixed,geometry


mover.modules=modules
