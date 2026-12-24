"""Map causal observations and occupancy bounds through the V2719 axis interface."""

import math

import numpy as np


# Derived from the V2852 generator ranges, including the maximum 0.70 m
# amplitude. These enclose actor centers. Collision inflation is separate.
PUBLIC_SUPPORT = {
    "horizontal_opening": ((0., 1.), (1.32, -2.17), (1.51, -.58)),
    "horizontal_approach": ((0., 1.), (1.69, -2.17), (1.91, -.58)),
    "vertical_opening": ((1., 0.), (.43, -1.58), (1.95, -1.36)),
    "vertical_approach": ((1., 0.), (.43, -2.03), (1.95, -1.82)),
}
PACKET_KEYS = {"native_tick", "time", "xy", "yaw", "ranges"}


class AxisFrame:
    """The underlying axis tracker always moves along its positive y axis."""

    def __init__(self, family):
        axis, self.world_low, self.world_high = PUBLIC_SUPPORT[family]
        self.rotate = axis == (1., 0.)

    def to_tracker(self, xy):
        xy = np.asarray(xy, dtype=float)
        return np.stack((-xy[..., 1], xy[..., 0]), axis=-1) if self.rotate else xy.copy()

    def tracker_box_to_world(self, lower, upper):
        lo, hi = np.asarray(lower, dtype=float), np.asarray(upper, dtype=float)
        if lo.shape != hi.shape or lo.shape[-1] != 2 or not (
            np.all(np.isfinite(lo)) and np.all(np.isfinite(hi)) and np.all(lo <= hi)
        ):
            raise ValueError("Malformed tracker bounds")
        if self.rotate:
            return np.stack((lo[..., 1], -hi[..., 0]), axis=-1), np.stack((hi[..., 1], -lo[..., 0]), axis=-1)
        return lo.copy(), hi.copy()

    def tracker_setup(self, public):
        known = public["known"]
        rectangles = [
            [-y, x, hy, hx] if self.rotate else [x, y, hx, hy]
            for x, y, hx, hy in known["known_rectangles"]
        ]
        circles = [[-y, x, r] if self.rotate else [x, y, r] for x, y, r in known["known_circles"]]
        return {
            "known": {"known_rectangles": rectangles, "known_circles": circles},
            **{key: public[key] for key in ("actuator_ids", "limits", "slew_per_second", "dt")},
        }

    def packet(self, packet):
        if set(packet) != PACKET_KEYS:
            raise ValueError("Tracker requires exactly the public observation fields")
        return {
            **packet, "xy": self.to_tracker(packet["xy"]).tolist(),
            "yaw": float(packet["yaw"]) + (math.pi / 2 if self.rotate else 0.),
            "ranges": list(packet["ranges"]),
        }

    def support_box(self, count):
        return tuple(np.broadcast_to(row, (count, 2)).copy() for row in (self.world_low, self.world_high))


class CausalTracker:
    """Bind the frozen axis tracker and periodic contractor by their public APIs."""

    def __init__(self, factory, public, family):
        self.frame = AxisFrame(family)
        self.gate = factory(self.frame.tracker_setup(public))
        self.clock = None
        self.previous_tick = -5
        self.history = []

    def observe(self, packet):
        tick = packet["native_tick"]
        if (type(tick) is not int or tick != self.previous_tick + 5
                or not math.isclose(packet["time"], .01 * tick, rel_tol=0., abs_tol=1e-8)):
            raise ValueError("Missing or out-of-order public observation")
        self.gate.observe(self.frame.packet(packet))
        self.previous_tick = tick
        self.clock = packet["time"]
        if self.gate.estimate is not None and tick % 50 == 0:
            cells = np.asarray(self.gate.estimate["outer_state_cells"])
            self.history.append((self.clock, cells[:, 0, 1].min(), cells[:, 1, 1].max()))

    def bounds(self, ages, periodic, union, *, axis_only):
        if self.clock is None:
            raise ValueError("Forecast requires a causal observation")
        ages = np.asarray(ages, dtype=float)
        if (ages.ndim != 1 or not len(ages) or not np.all(np.isfinite(ages))
                or ages[0] < 0 or np.any(np.diff(ages) < 0)):
            raise ValueError("Invalid forecast time offsets")
        broad = self.frame.support_box(len(ages))
        if self.gate.estimate is None:
            return "public_strip", broad
        current = self.gate.bundle()
        if current["tracked_at_s"] != self.clock:
            raise ValueError("Stale tracker bundle")
        cells = np.asarray(self.gate.estimate["outer_state_cells"])
        low, high = np.empty((len(ages), 2)), np.empty((len(ages), 2))
        low[:, 0], high[:, 0] = cells[:, 0, 0].min(), cells[:, 1, 0].max()
        for start in range(0, len(ages), 512):
            end = min(start + 512, len(ages))
            lo, hi = union.future_cells(cells, ages[start:end])
            low[start:end, 1], high[start:end, 1] = lo[:, :, 1].min(axis=1), hi[:, :, 1].max(axis=1)
        n = len(current["lo"])
        if (n > len(low) or not (np.all(low[:n] <= current["lo"].min(axis=1) + 1e-10)
                                 and np.all(high[:n] >= current["hi"].max(axis=1) - 1e-10))):
            raise ValueError("Axis bounds fail to enclose current reference bundle")

        def clipped(lo, hi):
            lo, hi = self.frame.tracker_box_to_world(lo, hi)
            lo, hi = np.maximum(lo, broad[0]), np.minimum(hi, broad[1])
            return (lo, hi) if np.all(lo <= hi) else None

        axis = clipped(low, high)
        if axis is None:
            return "public_strip", broad
        recent = [entry for entry in self.history if entry[0] >= self.clock - 40.]
        if not axis_only and len(recent) >= 3:
            interval = periodic.bounds(recent, self.clock + ages)
            if interval is not None:
                low[:, 1] = np.maximum(low[:, 1], interval[0])
                high[:, 1] = np.minimum(high[:, 1], interval[1])
                if np.all(low <= high) and (narrowed := clipped(low, high)) is not None:
                    return "periodic_history", narrowed
        return "axis_cells", axis
