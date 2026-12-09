"""Read out the V2907 response and arrival endpoints from retained records."""

from collections import defaultdict
import math

from experiments.v2856_confirmation_analysis_dry_run.analysis import (
    PHASES, VALID_OUTCOMES, contrast, index, intervals, sign_p,
)


METHODS = ("RP-CCR", "SCCR-CP")
LIMIT_NS = 60_000_000_000
STAGE_ORDER = (
    "sensor_start", "frame_ready", "proposal_returned", "certificate_complete",
    "command_sent", "first_nonzero_applied",
)


def first_reaction(events, *, observation_complete):
    """Compare host time only between events on the same monotonic clock."""
    points = index(events, "event")
    if not points or points.get("sensor_start", {}).get("native_tick") != 2200:
        raise ValueError("The reaction window must start at the common departure decision")
    if points.keys() - set(STAGE_ORDER):
        raise ValueError("Unknown reaction event")
    ordered = [points[name] for name in STAGE_ORDER if name in points]
    stamps = [point["monotonic_ns"] for point in ordered]
    ticks = [point["native_tick"] for point in ordered]
    if (any(type(stamp) is not int or stamp < 0 for stamp in stamps) or stamps != sorted(stamps)
            or any(type(tick) is not int or tick < 2200 for tick in ticks) or ticks != sorted(ticks)):
        raise ValueError("Inconsistent reaction clock")
    if "first_nonzero_applied" in points:
        if points.keys() != set(STAGE_ORDER):
            raise ValueError("Missing stage before applied control")
        delta = stamps[-1] - stamps[0]
        if delta <= LIMIT_NS:
            return {"observed": True, "restricted_seconds": delta / 1e9,
                    "applied_native_tick": ticks[-1]}
    return {"observed": False, "restricted_seconds": LIMIT_NS / 1e9 if observation_complete else None,
            "applied_native_tick": None}


def body_response(applied_tick, samples):
    """Return simulated time to the first five consecutive samples at target speed."""
    if type(applied_tick) is not int or applied_tick < 2200:
        raise ValueError("Invalid applied-control tick")
    consecutive = 0
    for expected, row in enumerate(samples, applied_tick + 1):
        tick, speed = row["native_tick"], row["translational_speed_m_s"]
        if tick != expected or not math.isfinite(speed) or speed < 0:
            raise ValueError("Invalid measured body-speed sequence")
        consecutive = consecutive + 1 if speed >= .03 else 0
        if consecutive == 5:
            return {"onset_ticks": tick - applied_tick - 4, "confirmed_ticks": tick - applied_tick}
    return None


def arrival(registry, results):
    """Keep all fixed-layout rows and stop inference on any primary missingness."""
    registrations = index(registry["assignments"], "assignment_id")
    observed = index(results, "assignment_id")
    if len(registrations) != 96 or registrations.keys() != observed.keys():
        raise ValueError("Expected all 96 registered assignment dispositions")
    tasks = index(registry["tasks"], "task_id")
    grouped = defaultdict(list)
    for layout in registry["layouts"]:
        grouped[layout["family"]].append(layout["layout_id"])
    groups = [sorted(group) for _, group in sorted(grouped.items())]
    if len(groups) != 4 or any(len(group) != 4 for group in groups):
        raise ValueError("Layout stratum counts changed")
    arms = {}
    known = VALID_OUTCOMES | {"technical_censor", "unexecuted"}
    for key, row in registrations.items():
        task, result = tasks[row["task_id"]], observed[key]
        value = result["classification"]
        if value not in known or type(result["independent_audit_complete"]) is not bool:
            raise ValueError(f"Invalid outcome for {key}")
        if value in VALID_OUTCOMES and not result["independent_audit_complete"]:
            raise ValueError(f"Missing independent audit for {key}")
        arm = (row["layout_id"], task["condition"], row["method"])
        if row["layout_id"] != task["layout_id"] or row["method"] not in METHODS or arm in arms:
            raise ValueError(f"Assignment binding changed for {key}")
        arms[arm] = int(value == "strict_arrival") if value in VALID_OUTCOMES else None
    comparator = METHODS[1]
    effects, result = contrast(groups, arms, PHASES, comparator)
    _, static = contrast(groups, arms, ("static",), comparator)
    missing = sum(arms[layout, phase, method] is None
                  for group in groups for layout in group for phase in PHASES for method in METHODS)
    result["primary_missing_arms"] = missing
    result["test_run"] = missing == 0
    if missing == 0:
        result["sign_p_two_sided"] = float(sign_p(result["wins"], result["losses"]))
        result["paired_stratified_95"] = intervals(groups, {comparator: effects}, (comparator,))[comparator]["nominal_95"]
    return {"dynamic": result, "static_descriptive": static}
