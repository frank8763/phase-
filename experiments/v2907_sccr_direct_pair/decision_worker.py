"""Keep proposal return and full-brake certification separate for V2907 timing."""

import json
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget, STOP_TICKS
from experiments.v2884_confirmation_g3_episode_contract.drive import Proposal, identity
from experiments.v2884_confirmation_g3_episode_contract.episode import MOTION_CAP
from experiments.v2887_confirmation_g3_candidate_selection.select_candidate import choose


COMMON = {"operation", "method", "origin", "public", "history", "dynamic", "wall_seconds"}
OPERATIONS = {
    "rp_proposal": ("RP-CCR", {"route"}),
    "rp_certificate": ("RP-CCR", {"route", "proposal", "remaining"}),
    "sccr_certificate": ("SCCR-CP", {"command", "remaining"}),
}
PUBLIC = {"known", "actuator_ids", "limits", "slew_per_second", "dt"}
MAP = {"layout_id", "known_rectangles", "known_circles"}
SCAN = {"native_tick", "time", "xy", "yaw", "ranges"}
ROUTE = {"path", "goal_xy", "goal_yaw"}
ROOT_FIELDS = {"body", "body_measured_at", "controller_memory", "dynamic_discovered", "lateral_m_s",
               "native_tick", "sent_at", "sim_time", "steering", "velocity"}
SCCR_CADENCE = 5


def verify_request(request):
    operation = request.get("operation")
    if operation not in OPERATIONS:
        raise ValueError("Unknown V2907 decision operation")
    method, extra = OPERATIONS[operation]
    if set(request) != COMMON | extra or request["method"] != method or type(request["dynamic"]) is not bool:
        raise ValueError("Unexpected V2907 decision fields or method")
    public, root, history = request["public"], request["origin"], request["history"]
    if set(public) != PUBLIC or set(public["known"]) != MAP or public["dt"] != .01:
        raise ValueError("Decision worker accepts only the common public setup")
    if set(root) - ROOT_FIELDS:
        raise ValueError("Unexpected field in the measured plant root")
    tick = root["native_tick"]
    if (type(tick) is not int or tick < STOP_TICKS or tick % SCCR_CADENCE
            or len(history) != tick // SCCR_CADENCE + 1
            or any(set(packet) != SCAN or packet["native_tick"] != index * SCCR_CADENCE
                   for index, packet in enumerate(history))
            or root["sim_time"] != history[-1]["time"]
            or root["body"][:2] != history[-1]["xy"]):
        raise ValueError("Decision root and latest causal scan differ")
    if "route" in extra and set(request["route"]) != ROUTE:
        raise ValueError("Decision worker accepts only the registered public route fields")
    if "remaining" in extra and (type(request["remaining"]) is not int
                                  or not SCCR_CADENCE <= request["remaining"] <= MOTION_CAP):
        raise ValueError("Remaining common motion budget is invalid")
    return operation


def certify_sccr(command, certify, budget, emit):
    """Check the original projected request for its five measured steps."""
    budget.remaining()
    if (type(command) is not list or len(command) != 3 or command[2] is not False
            or any(type(value) not in (int, float) or not math.isfinite(value) for value in command[:2])):
        raise ValueError("Invalid SCCR-CP projected command")
    speed, yaw = command[:2]
    if abs(speed) > .1 or abs(yaw) > abs(speed) / 1.32 + 1e-12:
        raise ValueError("SCCR-CP projection contradicts its command domain")
    if speed < .005:
        return Proposal("bounded_nonarrival", 1, ()), "outside_common_forward_domain"
    motion = np.tile([speed, yaw], (SCCR_CADENCE, 1))
    combined = np.vstack((motion, np.zeros((STOP_TICKS, 2))))
    proof, _ = certify(combined, budget)
    budget.remaining()
    emit({"motion_ticks": SCCR_CADENCE, "proof": proof})
    if proof["admitted"]:
        return Proposal("forward", 1, (SCCR_CADENCE,), motion, proof), None
    return Proposal("safety_refusal", 1, (SCCR_CADENCE,)), "complete_motion_and_stop_refused"


def evaluate(request, propose, certifier, budget):
    """Run one data-only operation. The parent owns all simulated commands."""
    operation = verify_request(request)
    origin, method = request["origin"], request["method"]
    result = {"operation": operation, "method": method, "decision_tick": origin["native_tick"],
              "origin_sha256": identity(origin)}
    budget.remaining()
    if operation == "rp_proposal":
        result["proposal"] = propose(request)
    else:
        certify, forecast_mode = certifier(request)
        checks = []
        if operation == "sccr_certificate":
            decision, rejection = certify_sccr(request["command"], certify, budget, checks.append)
        else:
            proposal = request["proposal"]
            if set(proposal) != {"origin_sha256", "reply"} or proposal["origin_sha256"] != result["origin_sha256"]:
                raise ValueError("The native proposal is for a different measured root")
            decision = choose(method, proposal["reply"], origin, request["route"]["goal_xy"],
                              request["remaining"], certify, budget, checks.append)
            rejection = None if decision.commands is not None else decision.reason
        result.update(reason=decision.reason, solver_calls=decision.solver_calls,
                      certificate_durations=list(decision.certificate_durations), proof=decision.proof,
                      commands=None if decision.commands is None else decision.commands.tolist(),
                      certificates=checks, forecast=forecast_mode, rejection=rejection)
    budget.remaining()
    return result


def exchange(operation, method, origin, public, history, dynamic, budget, **fields):
    """Receive a measured-root reply within the parent's remaining budget."""
    request = {"operation": operation, "method": method, "origin": origin, "public": public,
               "history": history, "dynamic": dynamic, "wall_seconds": budget.remaining(), **fields}
    verify_request(request)
    try:
        raw = budget.worker([sys.executable, "-B", str(Path(__file__).resolve())], data=inputs.encode(request))
    except subprocess.CalledProcessError as error:
        detail = error.stderr.decode(errors="replace")[-3000:]
        raise ValueError(f"V2907 {operation} failed: {detail}") from error
    result = json.loads(raw)
    if (result["operation"] != operation or result["method"] != method
            or result["decision_tick"] != origin["native_tick"] or result["origin_sha256"] != identity(origin)):
        raise ValueError("Decision worker replied to a different measured request")
    budget.remaining()
    return result


def main():
    if (os.sched_getaffinity(0) != {2} or os.environ.get("PHASE_REPO") != str(ROOT)
            or int(os.environ["PHASE_HOST_NET_INODE"]) == Path("/proc/self/ns/net").stat().st_ino):
        raise ValueError("Live V2907 decision work requires the isolated Phase CPU2 arm")
    from experiments.v2893_confirmation_g3_solver_output_binding import worker as frozen

    request = json.load(sys.stdin)
    verify_request(request)
    timer = DecisionBudget(seconds=request["wall_seconds"])
    runner, driver, fixed, policy = frozen.entry.contracts()

    def propose(data):
        origin, public, history = (data[name] for name in ("origin", "public", "history"))
        return frozen.native_proposal("RP-CCR", runner, driver, fixed, public, origin, history[-1],
                                      data["route"], {}, None)

    def certifier(data):
        origin, public, history = (data[name] for name in ("origin", "public", "history"))
        forecast_mode, bounds = None, None
        if data["dynamic"]:
            forecast_mode, bounds = frozen.forecast(runner, policy, public, history, 4300, axis_only=False)

        def certify(commands, deadline):
            deadline.remaining()
            proof, poses = frozen.entry.certify(runner, fixed, policy, public, origin, commands)
            if data["dynamic"]:
                proof = frozen.dynamic_proof(runner, policy, public, proof, poses, bounds)
            deadline.remaining()
            return proof, poses[-1].tolist()

        return certify, forecast_mode

    print(json.dumps(evaluate(request, propose, certifier, timer), allow_nan=False))


if __name__ == "__main__":
    main()
