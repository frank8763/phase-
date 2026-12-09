"""Verify the split proposal and brake boundaries without native solver calls."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np

from experiments.v2855_confirmation_offline_runtime_adapters.budget import (
    DecisionBudget, DecisionTimeout, PREDICTION_FLOOR_M, STOP_TICKS,
)
from experiments.v2884_confirmation_g3_episode_contract.drive import identity
from experiments.v2887_confirmation_g3_candidate_selection.select_candidate import choose
from experiments.v2907_sccr_direct_pair import decision_worker as worker


def request(operation, method, **data):
    history = [{"native_tick": tick, "time": .01 * tick, "xy": [0., 0.], "yaw": 0., "ranges": [3.] * 32}
               for tick in range(0, STOP_TICKS + 1, 5)]
    return {
        "operation": operation, "method": method, "dynamic": True, "wall_seconds": 60.,
        "origin": {"native_tick": STOP_TICKS, "sim_time": history[-1]["time"], "body": [0.] * 5},
        "history": history,
        "public": {"known": {"layout_id": "D101", "known_rectangles": [], "known_circles": []},
                   "actuator_ids": [], "limits": [], "slew_per_second": [], "dt": .01},
        **data,
    }


def refusal(call, text):
    try:
        call()
    except ValueError as error:
        assert text in str(error)
    else:
        raise AssertionError("Invalid request was accepted")


def main():
    assert os.sched_getaffinity(0) == {1}
    route = {"path": [[-.3, 0., 0.], [.7, 0., 0.]], "goal_xy": [1., 0.], "goal_yaw": 0.}
    now = [0.]
    budget = DecisionBudget(clock=lambda: now[0])
    native = {"code": 0, "actions": [[2, 800, 0.]]}
    trace = []

    def propose(_):
        trace.append("proposal")
        now[0] += 2.
        return native

    def check_brake(commands, bound, *, safe=True):
        assert bound is budget and np.array_equal(commands[-STOP_TICKS:], np.zeros((STOP_TICKS, 2)))
        trace.append(len(commands))
        proof = {"admitted": safe, "native": STOP_TICKS, "predicted_steps": len(commands), "legal": True,
                 "actor_lower_m": PREDICTION_FLOOR_M if safe else PREDICTION_FLOOR_M - .001,
                 "static_lower_m": .3, "stopped": True}
        return proof, [.1, 0., 0.]

    def context(_):
        return check_brake, "axis_cells"

    start = request("rp_proposal", "RP-CCR", route=route)
    reply = worker.evaluate(start, propose, context, budget)
    assert trace == ["proposal"] and reply["proposal"] == native and budget.remaining() == 58.
    cert = request("rp_certificate", "RP-CCR", route=route, remaining=800,
                   proposal={"origin_sha256": reply["origin_sha256"], "reply": native})
    actual = worker.evaluate(cert, propose, context, budget)
    assert trace == ["proposal", STOP_TICKS + 800]
    expected = choose("RP-CCR", native, cert["origin"], route["goal_xy"], 800, check_brake, budget, lambda _: None)
    assert actual["commands"] == expected.commands.tolist() and actual["proof"] == expected.proof
    assert actual["certificate_durations"] == list(expected.certificate_durations)
    assert actual["origin_sha256"] == identity(cert["origin"])

    sccr = request("sccr_certificate", "SCCR-CP", command=[.08, .04, False], remaining=800)
    admitted = worker.evaluate(sccr, propose, context, budget)
    assert admitted["commands"] == [[.08, .04]] * 5 and len(admitted["certificates"]) == 1
    assert admitted["proof"]["predicted_steps"] == STOP_TICKS + 5 and trace[-1] == STOP_TICKS + 5
    denied = worker.evaluate(sccr, propose,
                             lambda _: (lambda commands, bound: check_brake(commands, bound, safe=False), "axis_cells"),
                             budget)
    assert denied["reason"] == "safety_refusal" and denied["commands"] is None
    reverse = {**sccr, "command": [-.08, -.04, False]}
    calls = len(trace)
    rejected = worker.evaluate(reverse, propose, context, budget)
    assert rejected["rejection"] == "outside_common_forward_domain" and len(trace) == calls
    assert rejected["commands"] is None

    stale = deepcopy(cert)
    stale["proposal"]["origin_sha256"] = "0" * 64
    refusal(lambda: worker.evaluate(stale, propose, context, budget), "different measured root")
    refusal(lambda: worker.verify_request({**sccr, "history": sccr["history"][1:]}), "causal scan differ")
    refusal(lambda: worker.verify_request({**sccr, "origin": {**sccr["origin"], "actor_xy": [0., 0.]}}),
            "field in the measured plant root")

    now[0] = 59.
    try:
        worker.evaluate(start, propose, context, budget)
    except DecisionTimeout:
        assert now[0] == 61.
    else:
        raise AssertionError("A late proposal escaped the common budget")

    sources = [Path(__file__).resolve(), Path(worker.__file__).resolve()]
    print(json.dumps({
        "status": "SPLIT_DECISION_AND_BRACKETING_BRAKE_VERIFIED_OFFLINE",
        "rp_ccr_frozen_selection_parity": True,
        "sccr_motion_ticks": 5, "sccr_brake_ticks": STOP_TICKS,
        "root_lidar_and_schema_refusals": 3,
        "outside_forward_domain_preserves_request": True,
        "late_reply_refused": True,
        "source_sha256": {str(path.relative_to(worker.ROOT)): sha256(path.read_bytes()).hexdigest()
                          for path in sources},
        "native_proposer_actor_and_vehicle_calls": 0,
        "heldout_outcomes_read": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
