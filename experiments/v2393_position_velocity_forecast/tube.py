"""Constrain sinusoidal coefficient boxes with causal position and velocity ranges."""
import numpy as np


def bounds(reference, observations, future):
    time, lower, upper, velocity_lo, velocity_hi = np.asarray(observations, dtype=float).T
    if len(time) < 3:
        return None
    anchor = time[-1]
    past, future = time-anchor, np.asarray(future)-anchor
    minimum, maximum = np.full(len(future), np.inf), np.full(len(future), -np.inf)
    valid = False
    epsilon = reference.EPS
    for left, right in zip(reference.EDGES[:-1], reference.EDGES[1:]):
        frequency = (left+right)*.5
        width = (right-left)*.5
        amplitude = min(.08/left, .005/left**2)
        pos_error = amplitude*abs(past)*width+epsilon
        vel_error = amplitude*width*(1+frequency*abs(past))+epsilon
        matrix = np.vstack((reference.design(past, frequency), np.column_stack((
            np.zeros(len(past)), -frequency*np.sin(frequency*past), frequency*np.cos(frequency*past)))))
        observed_lo = np.r_[lower-pos_error, velocity_lo-vel_error]
        observed_hi = np.r_[upper+pos_error, velocity_hi+vel_error]
        box_lo = np.array([[(lower-pos_error).max()-amplitude, -amplitude, -amplitude]])-epsilon
        box_hi = np.array([[(upper+pos_error).min()+amplitude, amplitude, amplitude]])+epsilon
        if np.any(box_lo > box_hi):
            continue
        for _ in range(8):
            box_lo, box_hi = reference.contract(box_lo, box_hi, matrix, observed_lo, observed_hi)
            if not len(box_lo):
                break
            idx = np.arange(len(box_lo))
            axis = np.argmax(box_hi-box_lo, axis=1)
            middle = (box_lo[idx, axis]+box_hi[idx, axis])*.5
            upper_half, lower_half = box_lo.copy(), box_hi.copy()
            upper_half[idx, axis], lower_half[idx, axis] = middle, middle
            box_lo, box_hi = np.vstack((box_lo, upper_half)), np.vstack((lower_half, box_hi))
        if len(box_lo):
            box_lo, box_hi = reference.contract(box_lo, box_hi, matrix, observed_lo, observed_hi)
        if not len(box_lo):
            continue
        valid = True
        weights = reference.design(future, frequency)
        center = weights @ ((box_lo+box_hi)*.5).T
        radius = abs(weights) @ ((box_hi-box_lo)*.5).T
        pad = amplitude*abs(future)*width + epsilon
        minimum = np.minimum(minimum, (center-radius).min(axis=1)-pad)
        maximum = np.maximum(maximum, (center+radius).max(axis=1)+pad)
    return (minimum, maximum) if valid else None
