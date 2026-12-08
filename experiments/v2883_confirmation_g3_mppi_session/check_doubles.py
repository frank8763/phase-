"""Verify the episode session interface with a fake native bridge on CPU6."""

import json
import os

from peer import Session, serve, seed_row


class NativeDouble:
    def __init__(self, status=0):
        self.status = status
        self.created = self.destroyed = 0
        self.ticks = []

    def phase_mppi_create(self):
        self.created += 1
        return 17

    def phase_mppi_call_count(self, handle):
        assert handle == 17
        return len(self.ticks)

    def phase_mppi_solve(self, handle, tick, pose, route, count, grid, width, height, cell,
                         x, y, footprint, vertices, command):
        assert handle == 17 and width == height == 120 and count == 2 and vertices == 36
        self.ticks.append(tick)
        command[:] = [.04, .01]
        return self.status

    def phase_mppi_error(self, text, length):
        text.value = b"fixture native failure"

    def phase_mppi_destroy_impl(self, handle):
        assert handle == 17
        self.destroyed += 1


def rejected(function, argument, error_type):
    try:
        function(argument)
    except error_type:
        return
    raise AssertionError(f"Expected {error_type.__name__}")


def main():
    assert os.sched_getaffinity(0) == {6}
    seed = seed_row("D101")
    request = {"tick": 2200, "pose": [0.] * 5, "route": [[0., 0., 0.], [1., 0., 0.]],
               "cells": [0] * 14400, "origin": [-3., -3.], "footprint": [[0., 0.]] * 36}
    native = NativeDouble()
    loads, replies = [], []
    def load(registered):
        loads.append(registered)
        return native, registered

    serve(iter(map(json.dumps, [{"seed": seed}, request, {**request, "tick": 2700},
                                {**request, "tick": 4800}])), replies.append, load)
    assert len(loads) == native.created == native.destroyed == 1
    assert native.ticks == [2200, 2700, 4800]
    assert replies[0]["seed"] == seed
    assert [row["episode_solver_calls"] for row in replies[1:]] == [1, 2, 3]

    session = Session(seed, load)
    for invalid in ({**request, "actor": {}}, {**request, "tick": 2201},
                    {**request, "pose": [0., 0., float("inf"), 0., 0.]},
                    {**request, "route": [[0., 0., 0.]]}):
        rejected(session.solve, invalid, ValueError)
    session.solve(request)
    rejected(session.solve, request, ValueError)
    session.close()
    rejected(session.solve, request, RuntimeError)

    faulty = NativeDouble(status=-3)
    session = Session(seed, lambda registered: (faulty, registered))
    assert session.solve(request)["command"] is None
    rejected(session.solve, {**request, "tick": 2700}, RuntimeError)
    session.close()
    assert faulty.ticks == [2200] and faulty.destroyed == 1
    print(json.dumps({"passed": True, "mock_multidecision_calls": 3, "invalid_inputs_rejected": 7,
                      "new_native_queries": 0, "new_vehicle_steps": 0, "formal_assignments": 0}))


if __name__ == "__main__":
    main()
