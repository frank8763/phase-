"""Outer interval boxes constrained by the complete periodic observation history."""
import numpy as np

EDGES = np.linspace(.055, .075, 81)
EPS = 1e-8


def design(time, frequency):
    angle = np.asarray(time)*frequency
    return np.stack((np.ones_like(angle), np.cos(angle), np.sin(angle)), axis=-1)


def contract(low, high, matrix, lower, upper):
    # An interval strip constrains each coordinate when the remaining two
    # coordinates range over their current box. No midpoint is treated as data.
    for _ in range(3):
        first, last = low[:, None, :]*matrix, high[:, None, :]*matrix
        low_parts, high_parts = np.minimum(first, last), np.maximum(first, last)
        low_total, high_total = low_parts.sum(axis=2), high_parts.sum(axis=2)
        possible = np.all((low_total <= upper+EPS) & (high_total >= lower-EPS), axis=1)
        low, high = low[possible], high[possible]
        if not len(low):
            break
        constrained_l = lower[:, None]-high_total[possible, :, None]+high_parts[possible]-EPS
        constrained_u = upper[:, None]-low_total[possible, :, None]+low_parts[possible]+EPS
        with np.errstate(divide="ignore", invalid="ignore"):
            implied_l = np.where(matrix > 1e-6, constrained_l/matrix,
                                 np.where(matrix < -1e-6, constrained_u/matrix, -np.inf))
            implied_u = np.where(matrix > 1e-6, constrained_u/matrix,
                                 np.where(matrix < -1e-6, constrained_l/matrix, np.inf))
        tightened_l = np.maximum(low, np.max(implied_l, axis=1)-EPS)
        tightened_u = np.minimum(high, np.min(implied_u, axis=1)+EPS)
        nonempty = np.all(tightened_l <= tightened_u, axis=1)
        low, high = tightened_l[nonempty], tightened_u[nonempty]
        if not len(low):
            break
    return low, high


def bounds(observations, future):
    time, lower, upper = np.asarray(observations, dtype=float).T
    if len(time) < 3:
        return None
    anchor = time[-1]
    present, query = time-anchor, np.asarray(future)-anchor
    hull_l, hull_u = np.full(len(query), np.inf), np.full(len(query), -np.inf)
    admitted = 0
    for w0, w1 in zip(EDGES[:-1], EDGES[1:]):
        center, width = (w0+w1)/2, (w1-w0)/2
        amplitude = min(.08/w0, .005/w0**2)
        error = amplitude*abs(present)*width+EPS
        matrix = design(present, center)
        lo, hi = lower-error, upper+error
        low = np.array([[lo.max()-amplitude, -amplitude, -amplitude]])-EPS
        high = np.array([[hi.min()+amplitude, amplitude, amplitude]])+EPS
        if np.any(low > high):
            continue
        for _ in range(8):
            low, high = contract(low, high, matrix, lo, hi)
            if not len(low):
                break
            idx = np.arange(len(low))
            axis = np.argmax(high-low, axis=1)
            midpoint = (low[idx, axis]+high[idx, axis])/2
            second_low, first_high = low.copy(), high.copy()
            first_high[idx, axis], second_low[idx, axis] = midpoint, midpoint
            low, high = np.vstack((low, second_low)), np.vstack((first_high, high))
        if len(low):
            low, high = contract(low, high, matrix, lo, hi)
        if not len(low):
            continue
        admitted += len(low)
        weights = design(query, center)
        midpoint, radius = (low+high)/2, (high-low)/2
        prediction = weights @ midpoint.T
        support = np.abs(weights) @ radius.T
        padding = amplitude*abs(query)*width+EPS
        hull_l = np.minimum(hull_l, np.min(prediction-support, axis=1)-padding)
        hull_u = np.maximum(hull_u, np.max(prediction+support, axis=1)+padding)
    if admitted == 0:
        return None
    return hull_l, hull_u
