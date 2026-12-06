"""Keep the original proposal and certify one faster alternative per selection."""
import math

import numpy as np

from dispatch import EXP, PARENT, load


worker = load(EXP / PARENT.name / "run.py", "phase_v2757_original_north_offset")
reference = worker.reference
STOP, tape, scoped, stopped = worker.STOP, worker.tape, worker.scoped, worker.stopped
execute, public_task = worker.execute, worker.public_task
original_modules = worker.modules


def modules():
    static, capture, bound_worker, environment = original_modules()
    select = capture.select

    def select_speed(query, method, vehicle, task, origin_packet, root, bounds, active_worker, fixed,
                     policy, field, public, remaining, stream):
        original, classification, reason = select(query, method, vehicle, task, origin_packet, root,
                                                   bounds, active_worker, fixed, policy, field, public, remaining, stream)
        if original is None:
            return original, classification, reason
        nominal, _, requests = original
        duration = len(requests)
        assert method == "RP-CCR" and duration == nominal["motion_native"] and np.all(requests[:, 0] == .08)
        faster = np.column_stack((np.full(duration, .10), requests[:, 1] / .08 * .10))
        assert (np.abs(faster[:, 1]) <= .10 / 1.32 + 1e-12).all()
        sequence = np.vstack((faster, np.zeros((STOP, 2))))
        count = len(sequence) + 1
        try:
            proof, authority, predicted = active_worker.committed.sequence_proof(
                fixed, active_worker.exact, public, policy, field, root, (bounds[0][:count], bounds[1][:count]), sequence)
        except (AssertionError, RuntimeError, ValueError) as error:
            capture.write(stream, {"kind": "speed_candidate_error", "native": vehicle.count, "motion_native": duration,
                                   "error": f"{type(error).__name__}: {error}"})
            return original, classification, reason
        progress = math.dist(vehicle.body()[:2], task["goal_xy"]) - math.dist(predicted[-1, :2], task["goal_xy"])
        terminal = capture.pose_reached(predicted[-1], task)
        chosen = proof["admitted"] and progress >= .005 and progress - nominal["goal_progress_m"] >= .005
        chosen = chosen and (not nominal["predicted_goal"] or terminal)
        evidence = {"attempt": nominal["attempt"], "motion_native": duration, "goal_progress_m": progress,
                    "requests_sha256": active_worker.committed.digest(sequence), "predicted_goal": terminal,
                    "proof": proof, "request_speed_m_s": .10}
        capture.write(stream, {"kind": "speed_candidate", "native": vehicle.count, **evidence, "selected": chosen,
                               "nominal_requests_sha256": nominal["requests_sha256"]})
        return ((evidence, authority, faster), None, None) if chosen else (original, classification, reason)

    capture.select = select_speed
    return static, capture, bound_worker, environment


if __name__ == "__main__":
    worker.modules = modules
    worker.main()
