"""Bind the established causal forecast to the V2852 family and world axis."""

import numpy as np

from experiments.v2870_confirmation_g2_dynamic_inputs.public_support import (
    public_support, tracker_frame_box, tracker_frame_packet,
)


def family_prior(public):
    # The public layout identifier selects a generator family, never an actor draw.
    family_digit = public["known"]["layout_id"][1]
    family = {"1": "horizontal_opening", "2": "horizontal_approach",
              "3": "vertical_opening", "4": "vertical_approach"}[family_digit]
    return public_support(family)


def public_bounds(public, horizon):
    prior = family_prior(public)
    shape = (horizon + 1, 2)
    return tuple(np.broadcast_to(prior[key], shape) for key in ("center_lo_xy", "center_hi_xy"))


def forecast(runner, policy, public, history, horizon, *, axis_only):
    prior = family_prior(public)
    axis = prior["moving_axis"]
    committed = runner.committed
    dense = committed.reference.modules()[1]
    factory = dense.ref.GATES["RP-CCR-AXIS"]
    setup = committed.reference.rotate.rotate_setup(public) if axis == 0 else public
    tracker = factory(setup)
    observed = []
    previous = -5
    for packet in history:
        assert set(packet) == {"native_tick", "time", "xy", "yaw", "ranges"}
        assert packet["native_tick"] == previous + 5
        assert abs(packet["time"] - packet["native_tick"] * .01) <= 1e-8
        previous = packet["native_tick"]
        tracker.observe(tracker_frame_packet(packet, axis))
        if tracker.estimate is not None and previous % 50 == 0:
            cells = np.asarray(tracker.estimate["outer_state_cells"])
            observed.append((packet["time"], float(cells[:, 0, 1].min()), float(cells[:, 1, 1].max())))
    clock = history[-1]["time"]
    shape = (horizon + 1, 2)
    strip = (np.asarray(prior["center_lo_xy"]), np.asarray(prior["center_hi_xy"]))
    broad = public_bounds(public, horizon)
    if tracker.estimate is None:
        return "public_strip", broad
    assert tracker.estimate["time"] == clock
    ages = np.arange(horizon + 1) * .01
    cells = np.asarray(tracker.estimate["outer_state_cells"])
    local_lo, local_hi = map(np.asarray, tracker_frame_box(*strip, axis))
    low, high = [np.empty(shape) for _ in range(2)]
    for begin in range(0, len(ages), 512):
        end = min(begin + 512, len(ages))
        lo, hi = policy.union_belief.future_cells(cells, ages[begin:end])
        low[begin:end, 1], high[begin:end, 1] = lo[:, :, 1].min(axis=1), hi[:, :, 1].max(axis=1)
    low[:, 0], high[:, 0] = cells[:, 0, 0].min(), cells[:, 1, 0].max()
    low, high = np.maximum(low, local_lo), np.minimum(high, local_hi)
    if np.any(low > high):
        return "public_strip", broad

    mode = "axis_cells"
    recent = [item for item in observed if item[0] >= clock - 40.]
    if not axis_only and len(recent) >= 3:
        interval = runner.worker.periodic.bounds(recent, clock + ages)
        if interval is not None:
            tight_lo = np.maximum(low[:, 1], interval[0])
            tight_hi = np.minimum(high[:, 1], interval[1])
            if np.all(tight_lo <= tight_hi):
                low[:, 1], high[:, 1] = tight_lo, tight_hi
                mode = "periodic_history"
    if axis == 0:
        low, high = np.column_stack((low[:, 1], -high[:, 0])), np.column_stack((high[:, 1], -low[:, 0]))
    return mode, (low, high)


def dynamic_proof(runner, policy, public, static_proof, poses, bounds):
    low, high = (a[:len(poses)] for a in bounds)
    assert low.shape == high.shape == (len(poses), 2) and np.all(low <= high)
    field = policy.Gate(public).footprint
    clearance = policy.motion_tracker.paired_rectangle_clearance(
        field, poses, (low + high) / 2, (high - low) / 2
    ) - runner.committed.shared.PADDING
    actor = float(clearance.min())
    return {**static_proof, "actor_lower_m": actor,
            "admitted": static_proof["admitted"] and actor >= runner.committed.FLOOR,
            "actor_box_low_sha256": runner.committed.digest(low),
            "actor_box_high_sha256": runner.committed.digest(high)}
