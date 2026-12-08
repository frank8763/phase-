"""Exercise retained brake, paired route and arm limits with synthetic data."""

import json
import os
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from episode import Episode, route_cursor, stopped_goal

ROOT_SHA = "5" * 64


def proof(tick, duration, *, actor=.4):
    return {"native": tick, "predicted_steps": duration + 2200, "static_lower_m": .4,
            "actor_lower_m": actor, "admitted": True, "legal": True}


def rejects(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError(f"Expected rejection by {function.__name__}")


def main():
    assert os.sched_getaffinity(0) == {6}
    axis = Episode("RP-CCR-AXIS", True)
    rejects(axis.begin, 2195)
    axis.begin(2200)
    rejects(axis.note_candidate, 2100)
    axis.note_solver_call()
    rejects(axis.note_solver_call)
    axis.note_candidate(2100)
    axis.retain_standalone(ROOT_SHA, proof(2200, 0))
    for attempt in range(4):
        start = 2200 + 500 * attempt
        if attempt:
            axis.begin(start)
        axis.commit_wait(ROOT_SHA, proof(start, 500))
        assert axis.stop_ticks(start + 500) == 2200
    axis.begin(4200)
    rejects(axis.commit_wait, ROOT_SHA, proof(4200, 500))
    axis.note_solver_call()
    axis.note_candidate(2100)
    valid = [[.08, 0.]] * 2100
    rejects(axis.commit_motion, [[-.02, 0.]] * 2100, ROOT_SHA, proof(4200, 2100))
    rejects(axis.commit_motion, valid, ROOT_SHA, proof(4200, 2100, actor=.24))
    rejects(axis.commit_motion, valid, ROOT_SHA, proof(4195, 2100))
    axis.commit_motion(valid, ROOT_SHA, proof(4200, 2100))
    rejects(axis.finish, 8499)
    axis.finish(8500)
    rejects(axis.begin, 8500)

    mppi = Episode("MPPI", False)
    mppi.begin(2200)
    rejects(mppi.commit_wait, ROOT_SHA, proof(2200, 500))
    for _ in range(12):
        mppi.note_solver_call()
        for duration in (2100, 1600, 800, 400, 160, 80, 5):
            mppi.note_candidate(duration)
    rejects(mppi.note_solver_call)
    rejects(mppi.note_candidate, 5)
    mppi.retain_standalone(ROOT_SHA, proof(2200, 0))
    mppi.finish(4400)

    path = np.column_stack((np.arange(8.), np.zeros(8), np.zeros(8)))
    cursor = route_cursor(path, [5.35, 0., 0.], 0)
    assert cursor == 5 and route_cursor(path, [2.30, 0., 0.], cursor) == cursor
    assert route_cursor(path, [7.30, 0., 0.], cursor) == 6
    goal = {"goal_xy": [7.3, 0.], "goal_yaw": 0.}
    assert stopped_goal([7.4, 0., 0.], [.02, 0.], goal)
    assert not stopped_goal([7.4, 0., 0.], [.031, 0.], goal)
    print(json.dumps({"passed": True, "dynamic_waits_checked": 4, "candidate_limit_checked": 84,
                      "retained_full_stop_ticks": 2200, "native_queries": 0, "formal_assignments": 0}))


if __name__ == "__main__":
    main()
