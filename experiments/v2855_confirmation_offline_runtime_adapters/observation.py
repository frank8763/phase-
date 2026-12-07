"""Build public lidar packets from the frozen noise law and registered clock."""

import math

import numpy as np

CADENCE = 5
RANGE_M = 3.
PACKET_KEYS = ("native_tick", "time", "xy", "yaw", "ranges")


def lidar_packet(binding, tick, time_s, xy, yaw, raw_lidar, corrupt):
    """Use the exact frozen corruptor passed by the evaluator."""
    if type(tick) is not int or tick < 0 or tick % CADENCE != 0:
        raise ValueError("Lidar tick is outside the registered cadence")
    if not math.isclose(time_s, tick * .01, rel_tol=0., abs_tol=1e-8):
        raise ValueError("Unexpected lidar clock")
    if binding["call_offset"] != 0 or binding["cadence_native_ticks"] != CADENCE:
        raise ValueError("Unexpected lidar seed indexing")
    pose = tuple(float(value) for value in xy)
    if len(pose) != 2 or not all(map(math.isfinite, (*pose, yaw))):
        raise ValueError("Nonfinite lidar pose")
    raw = np.asarray(raw_lidar, dtype=np.float32)
    if raw.shape != (32,) or not np.all(np.isfinite(raw)) or np.any((raw < 0) | (raw > 1)):
        raise ValueError("Expected 32 normalized rays in [0, 1]")
    values = corrupt(raw, binding["seed"], tick // CADENCE, "lidar", RANGE_M) * RANGE_M
    return public_packet({
        "native_tick": tick, "time": time_s, "xy": pose,
        "yaw": float(np.float32(yaw)), "ranges": values.tolist(),
    })


def public_packet(packet):
    """Project evaluator metadata away at the proposal boundary."""
    ranges = list(packet["ranges"])
    if len(ranges) != 32 or not all(math.isfinite(r) and 0 <= r <= RANGE_M for r in ranges):
        raise ValueError("Invalid public lidar vector")
    public = {key: packet[key] for key in PACKET_KEYS}
    public.update(xy=list(packet["xy"]), ranges=ranges)
    return public
