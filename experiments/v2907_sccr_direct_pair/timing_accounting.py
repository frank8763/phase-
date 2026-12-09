"""Summarize the common decision clock separately from vehicle and task time."""

from collections import defaultdict


STAGES = {
    "sensor_acquisition": ("sensor_start", "frame_ready"),
    "standalone_brake_and_proposal": ("frame_ready", "proposal_returned"),
    "candidate_certificate": ("proposal_returned", "certificate_complete"),
    "command_send_to_first_applied_step": ("command_sent", "first_nonzero_applied"),
}


def measure(decisions, task_wall_ns, native_steps):
    if type(task_wall_ns) is not int or task_wall_ns < 0 or type(native_steps) is not int or native_steps < 0:
        raise ValueError("Invalid elapsed time or vehicle exposure")
    collected = defaultdict(list)
    for decision in decisions:
        points = {row["event"]: row["monotonic_ns"] for row in decision["events"]}
        if len(points) != len(decision["events"]):
            raise ValueError("A timed stage has duplicate receipts")
        for name, (begin, end) in STAGES.items():
            if begin in points and end in points:
                elapsed = points[end] - points[begin]
                if type(elapsed) is not int or elapsed < 0:
                    raise ValueError("Invalid monotonic stage duration")
                collected[name].append(elapsed)
    if sum(sum(values) for values in collected.values()) > task_wall_ns:
        raise ValueError("Accounted stage time exceeds measured task wall time")
    return {"task_wall_seconds": task_wall_ns / 1e9, "vehicle_sim_seconds": native_steps * .01,
            "decision_count": len(decisions), "stages": {
                name: {"recorded_decisions": len(collected[name]), "wall_seconds": sum(collected[name]) / 1e9}
                for name in STAGES}}
