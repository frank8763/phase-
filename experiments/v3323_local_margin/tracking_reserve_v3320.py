"""Dimensioned tracking heuristic. Never grants authority to an unapproved plan."""
import math
def reserve(commands,static_lower_m):
    length=.01*math.fsum(abs(float(v)) for v,w in commands)
    turn=.01*math.fsum(abs(float(w)) for v,w in commands)
    # Average lateral displacement at half of the terminal angular tolerance,
    # scaled by total turning effort. This is not an error bound.
    allowance=.5*length*math.sin(.15)*min(1.,turn)
    return dict(travel=length,absolute_turn=turn,allowance=allowance,
        static_spare=static_lower_m-.15,
        refresh=bool(len(commands)>800 and static_lower_m-.15<allowance))
