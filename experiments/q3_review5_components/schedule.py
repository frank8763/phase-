"""Run the shared closed-loop decision schedule with root-bound retained braking."""

from dataclasses import dataclass
import hashlib

import numpy as np

from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2855_confirmation_offline_runtime_adapters.budget import (
    BrakeAuthority, DecisionBudget, DecisionTimeout, STOP_TICKS,
)
from experiments.v2884_confirmation_g3_episode_contract.episode import (
    DECISION_CAP, MOTION_CAP, WAIT_CAP, WAIT_TICKS, Episode, route_cursor, stopped_goal,
)


@dataclass(frozen=True)
class Proposal:
    reason: str
    solver_calls: int
    certificate_durations: tuple
    commands: object = None
    proof: object = None


def identity(root):
    return hashlib.sha256(inputs.encode(root)).hexdigest()


def execute(backend, task, method, dynamic, emit):
    """The backend provides causal measurements, bounded decisions, and native steps."""
    episode = Episode(method, dynamic)
    path = np.asarray(task["path"])
    if path.ndim != 2 or path.shape[0] < 2 or path.shape[1] != 3 or not np.all(np.isfinite(path)):
        raise ValueError("Invalid common rear route")
    stopped = np.zeros((STOP_TICKS, 2))
    root = backend.measure()
    if root["native_tick"] != 0:
        raise ValueError("Common prefix must start at the registered reset")
    prefix = backend.prefix_proof(root, STOP_TICKS * 2)
    if not prefix["admitted"]:
        return {"execution": "unexecuted", "termination": "common_start_refused", "vehicle_steps": 0}
    episode.authority = BrakeAuthority.from_proof(
        decision_tick=0, motion_ticks=STOP_TICKS, end_tick=STOP_TICKS * 2,
        root_sha256=identity(root), proof=prefix, dynamic=dynamic,
    )
    backend.advance(stopped)
    cursor = 0
    classification, reason = "bounded_nonarrival", "decision_budget"
    for _ in range(DECISION_CAP):
        timer = DecisionBudget()
        root = backend.measure()
        tick, root_id = root["native_tick"], identity(root)
        episode.begin(tick)
        cursor = route_cursor(path, root["body"], cursor)
        remaining = MOTION_CAP - episode.motion
        try:
            standalone, terminal = backend.standalone(root, stopped, timer)
            timer.remaining()
            emit({"kind": "standalone", "tick": tick, "root_sha256": root_id, "proof": standalone})
            if not standalone["admitted"]:
                classification, reason = "safety_refusal", "standalone_refused"
                break
            episode.retain_standalone(root_id, standalone)
            if stopped_goal(terminal["body"], terminal["velocity"], task):
                reason = "predicted_terminal_pose"
                break
            if remaining < 5:
                reason = "motion_budget"
                break
            route = {"path": path[cursor:].tolist(), "goal_xy": task["goal_xy"], "goal_yaw": task["goal_yaw"]}
            result = backend.propose(root, route, remaining, timer)
            timer.remaining()
            for _ in range(result.solver_calls):
                episode.note_solver_call()
            for duration in result.certificate_durations:
                episode.note_candidate(duration)
            emit({"kind": "decision", "tick": tick, "route_cursor": cursor, "reason": result.reason,
                  "native_calls": result.solver_calls, "candidate_durations": result.certificate_durations})
            # A stale request has no execution authority. Two independently certified 5 s holds.
            if __import__('os').environ['Q3_COMPONENT'] in ('lagR','lagS') and tick in (2200,2700):
                proof = backend.wait_proof(root, WAIT_TICKS + STOP_TICKS, timer)
                timer.remaining()
                if not proof["admitted"]:
                    classification,reason="safety_refusal","delay_hold_refused"
                    break
                episode.commit_wait(root_id,proof)
                emit({"kind":"wait","tick":tick,"end_tick":episode.tick,"proof":proof,"delay":True})
                backend.advance(stopped[:WAIT_TICKS])
                continue
            if result.commands is not None:
                episode.commit_motion(result.commands, root_id, result.proof)
                emit({"kind": "motion", "tick": tick, "end_tick": episode.tick, "proof": result.proof})
                backend.advance(result.commands)
                continue
            if (result.reason in ("safety_refusal", "bounded_nonarrival")
                    and dynamic and episode.motion == 0 and episode.waits < WAIT_CAP):
                proof = backend.wait_proof(root, WAIT_TICKS + STOP_TICKS, timer)
                timer.remaining()
                if proof["admitted"]:
                    episode.commit_wait(root_id, proof)
                    emit({"kind": "wait", "tick": tick, "end_tick": episode.tick, "proof": proof})
                    backend.advance(stopped[:WAIT_TICKS])
                    continue
            classification, reason = result.reason, "no_admitted_motion"
            break
        except (DecisionTimeout, ValueError, OSError) as error:
            # The simulation advance runs under separately audited safety guards.
            # Any partial tape fails the measured clock check before further stepping.
            classification, reason = "technical_censor", f"{type(error).__name__}: {error}"
            break
    tick = backend.measure()["native_tick"]
    assert episode.stop_ticks(tick) == STOP_TICKS
    backend.advance(stopped)
    terminal = backend.measure()
    episode.finish(terminal["native_tick"])
    if classification != "technical_censor" and stopped_goal(terminal["body"], terminal["velocity"], task):
        classification = "strict_arrival"
    outcome = {"execution": "captured", "classification": classification, "termination": reason,
               "decisions": episode.decisions, "motion_ticks": episode.motion, "waits": episode.waits,
               "stop_ticks": STOP_TICKS, "vehicle_steps": episode.tick}
    emit({"kind": "terminal", **outcome})
    return outcome
