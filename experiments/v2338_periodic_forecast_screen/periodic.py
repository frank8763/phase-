"""Conservative periodic y intervals from consecutive causal outer observations."""
from itertools import combinations

import numpy as np

FREQUENCY_EDGES = np.linspace(.055, .075, 81)
SAMPLE_PERIOD_S = 2.5
ROUNDING_M = 1e-8


def basis(time, frequency):
    angle = np.asarray(time) * frequency
    return np.stack((np.ones_like(angle), np.cos(angle), np.sin(angle)), axis=-1)


def bounds(observations, future):
    """Intersect interval coefficient boxes from every well-conditioned triple."""
    if len(observations) < 3:
        return None
    time, lower, upper = np.asarray(observations).T
    triples = np.array(list(combinations(range(len(time)), 3)))
    feasible = []
    for left, right in zip(FREQUENCY_EDGES[:-1], FREQUENCY_EDGES[1:]):
        center = (left + right) / 2
        half_width = (right - left) / 2
        # Both caps hold for a sine term over its full period. For every
        # frequency in this cell, the argument perturbation is at most t*dω.
        amplitude = min(.08 / left, .005 / left**2)
        error = amplitude * np.abs(time) * half_width + ROUNDING_M
        system = basis(time[triples], center)
        stable = np.abs(np.linalg.det(system)) >= .025
        if not stable.any():
            return None  # The frequency cell may still be feasible.
        inverse = np.linalg.inv(system[stable])
        source = triples[stable]
        midpoint = (lower[source] + upper[source]) / 2
        radius = (upper[source] - lower[source]) / 2 + error[source]
        common_center = np.einsum("ijk,ik->ij", inverse, midpoint)
        common_radius = np.einsum("ijk,ik->ij", abs(inverse), radius) + ROUNDING_M
        lo = (common_center-common_radius).max(axis=0)
        hi = (common_center+common_radius).min(axis=0)
        lo[1:] = np.maximum(lo[1:], -amplitude)
        hi[1:] = np.minimum(hi[1:], amplitude)
        if np.any(lo > hi):
            continue
        query = basis(future, center)
        prediction = query @ ((lo+hi)/2)
        uncertainty = abs(query) @ ((hi-lo)/2) + amplitude * np.abs(future) * half_width + ROUNDING_M
        feasible.append((prediction-uncertainty, prediction+uncertainty))
    if not feasible:
        return None
    values = np.asarray(feasible)
    return values[:, 0].min(axis=0), values[:, 1].max(axis=0)
