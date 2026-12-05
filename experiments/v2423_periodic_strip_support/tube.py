"""Conservative harmonic support from signed observation triples."""
from itertools import combinations

import numpy as np

NUMERIC = 5e-8
OBSERVATIONS = 12
MAX_INVERSE = 1e4


def support(design, weights, triples, inverses, lower, upper, coef_bound):
    midpoint = (lower[triples] + upper[triples]) * .5
    radius = (upper[triples] - lower[triples]) * .5
    # Precompute a recoverable inverse residual against the exact selected
    # finite design. A nonzero residual is handled by the coefficient box.
    defect = np.eye(3) - inverses @ design[triples]
    padded = np.linalg.norm(defect, ord=np.inf, axis=(1, 2)) * coef_bound + NUMERIC
    lows, highs = [], []
    for group in np.array_split(weights, max(1, (len(weights)+255)//256)):
        multipliers = np.einsum("qc,tcd->qtd", group, inverses, optimize=True)
        central = np.einsum("qtd,td->qt", multipliers, midpoint)
        width = np.einsum("qtd,td->qt", abs(multipliers), radius)
        allowance = np.abs(group).sum(axis=1)[:, None]*padded + NUMERIC
        lows.append((central-width-allowance).max(axis=1))
        highs.append((central+width+allowance).min(axis=1))
    return np.concatenate(lows), np.concatenate(highs)


def bounds(reference, observations, future):
    """Return an outer envelope, or None for an unavailable calculation."""
    time, low, high = np.asarray(observations, dtype=float).T
    assert len(time) >= 3 and np.all(np.diff(time) > 0) and np.all(low <= high)
    past, future = time-time[-1], np.asarray(future)-time[-1]
    anchors = np.unique(np.round(np.linspace(0, len(time)-1, min(OBSERVATIONS,len(time)))).astype(int))
    all_triples = np.array(list(combinations(anchors,3)), dtype=int)
    lower, upper = np.full(len(future),np.inf), np.full(len(future),-np.inf)
    excluded, viable = 0, 0
    for left, right in zip(reference.EDGES[:-1], reference.EDGES[1:]):
        center, width = (left+right)*.5, (right-left)*.5
        amplitude = min(.08/left,.005/left**2)
        allowance = amplitude*np.abs(past)*width + NUMERIC
        obs_lower, obs_upper = low-allowance, high+allowance
        design = reference.design(past, center)
        matrices = design[all_triples]
        good = abs(np.linalg.det(matrices)) >= 1e-7
        if not np.any(good):
            return None
        triples = all_triples[good]
        inverse = np.linalg.inv(matrices[good])
        good = np.max(abs(inverse), axis=(1,2)) <= MAX_INVERSE
        triples, inverse = triples[good], inverse[good]
        if not len(triples):
            return None
        bias_bound = max(abs(obs_lower.max()-amplitude), abs(obs_upper.min()+amplitude))
        coef_bound = max(bias_bound, amplitude)
        past_lo, past_hi = support(design, design, triples, inverse, obs_lower, obs_upper, coef_bound)
        if np.any((past_hi < obs_lower) | (past_lo > obs_upper) | (past_lo > past_hi)):
            excluded += 1
            continue
        lo, hi = support(design, reference.design(future,center), triples, inverse,
                         obs_lower, obs_upper, coef_bound)
        padding = amplitude*np.abs(future)*width + NUMERIC
        lower = np.minimum(lower, lo-padding)
        upper = np.maximum(upper, hi+padding)
        viable += 1
    if viable == 0 or np.any(lower > upper):
        return None
    return lower, upper, {"frequency_cells_kept": viable, "frequency_cells_excluded": excluded}
