"""Solve and certify using only the current public request and causal history."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2860_confirmation_g2_first_probe")]
from experiments.v2860_confirmation_g2_first_probe import check as entry
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget, STOP_TICKS
from experiments.v2855_confirmation_offline_runtime_adapters.dwa import forward_query
from experiments.v2870_confirmation_g2_dynamic_inputs.forecast import dynamic_proof, forecast, public_bounds
from experiments.v2887_confirmation_g3_candidate_selection.select_candidate import choose


def native_proposal(method, runner, driver, fixed, public, origin, packet, route, source, out):
    if method in ("RP-CCR", "RP-CCR-AXIS"):
        proposed = entry.bind("v2669_vertical_rpccr_production_entry")
        library = proposed.library(proposed.PROPOSER)
        initial = fixed.rpccr_pose.initial(origin)
        initial["state"][4] = origin["lateral_m_s"]
        state = np.ascontiguousarray(initial["state"], dtype=np.float64)
        memory = np.r_[initial["last_ctrl"], initial["integral"]]
        import rpccr_planner

        parameters = rpccr_planner.PARAMETERS
        values = np.asarray([parameters["gain_a"], parameters["steering_rate_b"], *parameters["steering_discrete"],
                             *parameters["speed_discrete"], *parameters["lateral_discrete"],
                             parameters["curvature_speed_coefficient"]])
        return proposed.propose(library, public, route, origin, state, memory, np.asarray(public["limits"]),
                                np.asarray(public["slew_per_second"]), values)
    candidate = entry.bind("v2644_staggered_signed_native_entry")
    view = SimpleNamespace(body=lambda: tuple(origin["body"]), scan=lambda: packet,
                           count=origin["native_tick"])
    if method == "DWA":
        reference = entry.load(ROOT / "experiments/v1676_dwa_bounded_proposal/reference.py", "g3_frozen_dwa")
        config = ROOT / entry.inputs.DWA_CONFIG
        return forward_query(candidate, reference, config, source[entry.inputs.DWA_CONFIG],
                             source, view, {"leg": route["path"]})
    if method != "RPP":
        raise ValueError("MPPI proposals arrive from the persistent episode peer")
    candidate.GRID = out / "INPUTS"
    steering = np.zeros(10)
    steering[[7, 9]] = origin["steering"]["position"]
    memory = origin["controller_memory"]
    view.d = SimpleNamespace(time=packet["time"], qpos=steering)
    view.adapter = SimpleNamespace(last=np.asarray(memory["last_ctrl"]), integral=memory["integral"])
    view.out = out / "drive/PUBLIC_SOLVER"
    available = {**route, "leg": route["path"]}
    return candidate.rpp(driver, view, available, {}, view.out)


def verify_request(request):
    expected = {"mode", "public", "origin", "history", "method", "dynamic", "wall_seconds"}
    mode = request["mode"]
    extra = {"count"} if mode in ("prefix", "hold", "wait") else {"route", "remaining", "reply", "source", "out"}
    if mode not in ("prefix", "hold", "wait", "candidate") or set(request) != expected | extra:
        raise ValueError("Unexpected G3 decision fields")
    assert set(request["public"]) == {"known", "actuator_ids", "limits", "slew_per_second", "dt"}
    assert set(request["public"]["known"]) == {"layout_id", "known_rectangles", "known_circles"}
    origin, history = request["origin"], request["history"]
    if (not history or origin["native_tick"] != history[-1]["native_tick"]
            or set(history[-1]) != {"native_tick", "time", "xy", "yaw", "ranges"}
            or origin["sim_time"] != history[-1]["time"]):
        raise ValueError("Measured root and latest causal packet differ")
    if mode == "candidate":
        assert set(request["route"]) == {"path", "goal_xy", "goal_yaw"}
    return mode


def main():
    request = json.load(sys.stdin)
    mode = verify_request(request)
    timer = DecisionBudget(seconds=request["wall_seconds"])
    runner, driver, fixed, policy = entry.contracts()
    public, origin, history = (request[key] for key in ("public", "origin", "history"))
    method, dynamic = request["method"], request["dynamic"]
    forecast_mode, bounds = None, None
    if dynamic:
        if mode == "prefix":
            forecast_mode, bounds = "public_strip", public_bounds(public, request["count"])
        else:
            horizon = max(4300, request.get("count", 0))
            forecast_mode, bounds = forecast(runner, policy, public, history, horizon,
                                             axis_only=method == "RP-CCR-AXIS")

    def certify(commands, budget):
        budget.remaining()
        proof, poses = entry.certify(runner, fixed, policy, public, origin, commands)
        if dynamic:
            proof = dynamic_proof(runner, policy, public, proof, poses, bounds)
        budget.remaining()
        return proof, poses[-1].tolist()

    if mode == "candidate":
        reply = request["reply"]
        if method != "MPPI":
            if reply is not None:
                raise ValueError("Native reply must come from the bound worker")
            out = Path(request["out"])
            if out.parent != ROOT / "runs":
                raise ValueError("Candidate run escaped the Phase output directory")
            reply = native_proposal(method, runner, driver, fixed, public, origin, history[-1],
                                    request["route"], request["source"], out)
        checks = []
        decision = choose(method, reply, origin, request["route"]["goal_xy"], request["remaining"],
                          certify, timer, checks.append)
        result = {"reason": decision.reason, "solver_calls": decision.solver_calls,
                  "certificate_durations": decision.certificate_durations, "proof": decision.proof,
                  "commands": None if decision.commands is None else decision.commands.tolist(),
                  "native_reply": reply, "certificates": checks}
    else:
        proof, pose = certify(np.zeros((request["count"], 2)), timer)
        result = {"proof": proof, "terminal_body": pose}
    result["forecast"] = forecast_mode
    timer.remaining()
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
