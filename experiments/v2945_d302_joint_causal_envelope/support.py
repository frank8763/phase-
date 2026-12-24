"""Bound a shared harmonic using dual certificates on an outer polytope."""
from itertools import combinations, product

import numpy as np

ANCHOR = (1.13, 1.25)
AMPLITUDE = .70
EDGES = np.linspace(.055, .075, 81)
AGES = np.arange(4301) * .01
CENTER = np.array([sum(ANCHOR) * .5, 0., 0.])
RADIUS = np.array([(ANCHOR[1] - ANCHOR[0]) * .5, AMPLITUDE, AMPLITUDE])
ROUNDING = 1e-8
FACES = np.vstack((np.eye(3), -np.eye(3)))
LIMITS = FACES @ CENTER + np.tile(RADIUS, 2)
ANGLES = np.arange(16) * (2 * np.pi / 16)
TANGENTS = np.column_stack((np.zeros(16), np.cos(ANGLES), np.sin(ANGLES)))
CORNER_BITS = tuple(product((0, 1), repeat=3))


def system(observations, root_clock, cell):
    times, low, high = np.asarray(observations).T
    assert len(times) >= 3 and np.all(np.diff(times) > 0) and np.all(low <= high)
    times = times - root_clock
    assert times[-1] <= 1e-8 and times[0] >= -40 - 1e-8
    center = (EDGES[cell] + EDGES[cell + 1]) * .5
    half = (EDGES[cell + 1] - EDGES[cell]) * .5
    design = np.column_stack((np.ones(len(times)), np.cos(times * center), np.sin(times * center)))
    slack = AMPLITUDE * abs(times) * half + ROUNDING
    normals = np.vstack((FACES, TANGENTS, design, -design))
    limits = np.r_[LIMITS, np.full(len(TANGENTS), AMPLITUDE + ROUNDING), high + slack, -low + slack]
    return normals, limits, center, half


def directions(ages, frequency):
    return np.column_stack((np.ones(len(ages)), np.cos(ages * frequency), np.sin(ages * frequency)))


def dual(normals, limits, objectives, triples):
    """Upper support from nonnegative multipliers and a coefficient-box residual."""
    selected = normals[triples]
    weights = np.maximum(np.einsum("ni,nij->nj", objectives, np.linalg.inv(selected)), 0.)
    residual = objectives - np.einsum("ni,nij->nj", weights, selected)
    return (np.einsum("ni,ni->n", weights, limits[triples]) + residual @ CENTER
            + abs(residual) @ RADIUS + ROUNDING * (1 + weights.sum(axis=1)))


def corners():
    return [(CENTER + RADIUS * (1 - 2 * np.array(bits)),
             frozenset(j + 3 * bit for j, bit in enumerate(bits))) for bits in CORNER_BITS]


def clip(vertices, normal, bound, row):
    data = np.array([point for point, _ in vertices])
    signed = data @ normal - bound
    inside = signed <= 0
    if inside.all():
        return vertices
    if not inside.any():
        return []
    edges = {}
    for i, (_, planes) in enumerate(vertices):
        for edge in combinations(sorted(planes), 2):
            edges.setdefault(edge, []).append(i)
    clipped = [vertex for i, vertex in enumerate(vertices) if inside[i]]
    for edge, points in edges.items():
        if len(points) != 2:
            continue
        i, j = points
        if inside[i] == inside[j]:
            continue
        fraction = signed[i] / (signed[i] - signed[j])
        point = data[i] + fraction * (data[j] - data[i])
        active = frozenset((*edge, row))
        for k, (existing, planes) in enumerate(clipped):
            if abs(existing - point).max() < 1e-11:
                clipped[k] = (existing, planes | active)
                break
        else:
            clipped.append((point, active))
    return clipped


def select(normals, vertices, objectives):
    points = np.array([point for point, _ in vertices])
    indices = np.argmax(objectives @ points.T, axis=1)
    triples = np.empty((len(indices), 3), dtype=np.uint8)
    for i in np.unique(indices):
        choices = np.array(list(combinations(sorted(vertices[i][1]), 3)), dtype=np.uint8)
        determinants = abs(np.linalg.det(normals[choices]))
        best = int(determinants.argmax())
        # The public box always supplies a valid dual basis.
        triples[indices == i] = choices[best] if determinants[best] >= 1e-7 else (0, 1, 2)
    return triples


def derive(observations, root_clock, ages):
    high = np.full(len(ages), -np.inf)
    low = -high.copy()
    cells = len(EDGES) - 1
    triples = np.zeros((cells, 2, len(ages), 3), dtype=np.uint8)
    exclusions = np.full((cells, 4), -1, dtype=np.int16)
    box_fallback = []
    for cell in range(cells):
        normals, limits, center, half = system(observations, root_clock, cell)
        assert len(normals) < 256
        vertices = corners()
        for row in range(6, len(normals)):
            reduced = clip(vertices, normals[row], limits[row], row)
            if not reduced:
                objective = -normals[row:row + 1]
                witness = select(normals, vertices, objective)
                upper = dual(normals, limits, objective, witness)[0]
                if upper < -limits[row] - ROUNDING:
                    exclusions[cell] = [row, *witness[0]]
                else:
                    vertices = corners()
                    box_fallback.append(cell)
                break
            vertices = reduced
        if exclusions[cell, 0] >= 0:
            continue
        objective = directions(ages, center)
        query = np.vstack((objective, -objective))
        choices = select(normals, vertices, query)
        result = dual(normals, limits, query, choices).reshape((2, -1))
        allowance = AMPLITUDE * abs(ages) * half + ROUNDING
        high = np.maximum(high, result[0] + allowance)
        low = np.minimum(low, -result[1] - allowance)
        triples[cell] = choices.reshape((2, len(ages), 3))
    assert np.isfinite(low).all() and np.isfinite(high).all() and np.all(low <= high)
    return low, high, triples, exclusions, box_fallback
