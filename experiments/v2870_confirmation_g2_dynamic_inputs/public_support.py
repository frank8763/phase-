"""Public family-level actor support from the frozen V2852 generator limits."""

from dataclasses import dataclass
from decimal import Decimal
import math


@dataclass(frozen=True)
class FamilySupport:
    moving_axis: int
    station: tuple[str, str]
    moving_anchor: tuple[str, str]


# The station is constant on the orthogonal axis for one actor. These endpoints
# are taken from v2852_confirmation_redesign/build.py, before any layout draw.
FAMILIES = {
    "horizontal_opening": FamilySupport(1, ("1.32", "1.51"), ("-1.47", "-1.28")),
    "horizontal_approach": FamilySupport(1, ("1.69", "1.91"), ("-1.47", "-1.28")),
    "vertical_opening": FamilySupport(0, ("-1.58", "-1.36"), ("1.13", "1.25")),
    "vertical_approach": FamilySupport(0, ("-2.03", "-1.82"), ("1.13", "1.25")),
}
MAX_AMPLITUDE = Decimal(".70")


def public_support(family):
    spec = FAMILIES[family]
    moving_low, moving_high = map(Decimal, spec.moving_anchor)
    stationary_low, stationary_high = map(float, spec.station)
    lo = [stationary_low, stationary_low]
    hi = [stationary_high, stationary_high]
    lo[spec.moving_axis] = float(moving_low - MAX_AMPLITUDE)
    hi[spec.moving_axis] = float(moving_high + MAX_AMPLITUDE)
    return {
        "family": family, "moving_axis": spec.moving_axis, "center_lo_xy": lo, "center_hi_xy": hi,
        "actor_radius_m": .10, "max_speed_m_s": .0715, "periodic_omega_bounds_rad_s": [.055, .075],
    }


def tracker_frame_xy(x, y, moving_axis):
    """The existing fixed-axis tracker expects motion along its y axis."""
    if moving_axis == 0:
        return -y, x
    if moving_axis == 1:
        return x, y
    raise ValueError("Actor motion must be aligned with a world axis")


def tracker_frame_box(lo, hi, moving_axis):
    """Transform both corners while preserving interval orientation."""
    a, b = tracker_frame_xy(*lo, moving_axis), tracker_frame_xy(*hi, moving_axis)
    return tuple(map(min, zip(a, b))), tuple(map(max, zip(a, b)))


def world_frame_box(lo, hi, moving_axis):
    if moving_axis == 0:
        return (lo[1], -hi[0]), (hi[1], -lo[0])
    return tracker_frame_box(lo, hi, moving_axis)


def tracker_frame_packet(packet, moving_axis):
    if moving_axis == 0:
        return {**packet, "xy": list(tracker_frame_xy(*packet["xy"], moving_axis)),
                "yaw": float(packet["yaw"] + math.pi / 2)}
    if moving_axis == 1:
        return packet
    raise ValueError("Actor motion must be aligned with a world axis")
