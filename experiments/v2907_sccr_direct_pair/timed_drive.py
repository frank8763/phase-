"""Execute V2907's measured decisions with a retained full brake and parent timing."""

from copy import copy

import numpy as np

from experiments.v2855_confirmation_offline_runtime_adapters.budget import (
    BrakeAuthority, DecisionBudget, DecisionTimeout, STOP_TICKS,
)
from experiments.v2884_confirmation_g3_episode_contract.drive import identity
from experiments.v2884_confirmation_g3_episode_contract.episode import (
    DURATIONS, MOTION_CAP, WAIT_CAP, WAIT_TICKS, Episode, route_cursor, stopped_goal,
)
from experiments.v2907_sccr_direct_pair.decision_timing import DecisionTiming
from experiments.v2907_sccr_direct_pair.metrics import METHODS


# Both arms share the motion allowance and may make decisions at their own cadence.
# The smallest legal segment, permitted waits and one terminal decision bound the loop.
DECISIONS = MOTION_CAP // DURATIONS[-1] + WAIT_CAP + 1


class PairedEpisode(Episode):
    def __init__(self, method, dynamic):
        if method not in METHODS:
            raise ValueError("Unknown V2907 method")
        super().__init__("RP-CCR", dynamic)
        self.method = method

    def begin(self, tick):
        if self.finished or tick != self.tick or self.decision_tick is not None:
            raise ValueError("Decision requires a new measured root")
        if self.decisions >= DECISIONS:
            raise ValueError("Paired decision limit exhausted")
        self.decisions += 1
        self.attempts = self.certificates = 0
        self.decision_tick = tick


def execute(backend, task, method, dynamic, emit, *, timing=None):
    """The backend acquires real frames and advances the common vehicle.

    The advance method invokes on_send immediately before the first native
    motion command and on_applied with the measured count and command journal
    immediately after that step. Terminal measurements occur after the brake.
    A caller may retain the timing recorder when archiving an interrupted run.
    """
    episode = PairedEpisode(method, dynamic)
    timing = DecisionTiming() if timing is None else timing
    path = np.asarray(task["path"], dtype=float)
    if path.ndim != 2 or path.shape[0] < 2 or path.shape[1] != 3 or not np.isfinite(path).all():
        raise ValueError("Invalid common rear-axle route")
    stopped = np.zeros((STOP_TICKS, 2))
    initial_budget = DecisionBudget(clock=timing.seconds)
    root = backend.measure(initial_budget)
    if root["native_tick"] != 0:
        raise ValueError("Common prefix requires the registered reset")
    prefix = backend.prefix_proof(root, 2 * STOP_TICKS, initial_budget)
    initial_budget.remaining()
    if not prefix["admitted"]:
        return {"execution": "unexecuted", "termination": "common_start_refused", "vehicle_steps": 0,
                **timing.readout(observation_complete=False)}
    episode.authority = BrakeAuthority.from_proof(
        decision_tick=0, motion_ticks=STOP_TICKS, end_tick=2 * STOP_TICKS,
        root_sha256=identity(root), proof=prefix, dynamic=dynamic,
    )
    backend.advance(stopped, segment="initial_prefix")
    classification, reason, cursor = "bounded_nonarrival", "decision_budget", 0

    for _ in range(DECISIONS):
        tick = episode.tick
        timer = timing.begin(tick)
        try:
            root = backend.measure(timer)
            timing.stage("frame_ready")
            if root["native_tick"] != tick:
                raise ValueError("Measured decision moved from the authorized native tick")
            episode.begin(tick)
            root_id = identity(root)
            cursor = route_cursor(path, root["body"], cursor)
            remaining = MOTION_CAP - episode.motion
            standalone, terminal = backend.standalone(root, stopped, timer)
            timer.remaining()
            emit({"kind": "standalone", "tick": tick, "root_sha256": root_id, "proof": standalone})
            if not standalone["admitted"]:
                classification, reason = "safety_refusal", "standalone_refused"
                timing.finish_without_motion(classification)
                break
            episode.retain_standalone(root_id, standalone)
            predicted_goal = stopped_goal(terminal["body"], terminal["velocity"], task)
            if predicted_goal or remaining < DURATIONS[-1]:
                reason = "predicted_terminal_pose" if predicted_goal else "motion_budget"
                timing.finish_without_motion("bounded_nonarrival")
                break

            route = {"path": path[cursor:].tolist(), "goal_xy": task["goal_xy"], "goal_yaw": task["goal_yaw"]}
            proposal = backend.propose(root, route, cursor, timer)
            timing.stage("proposal_returned")
            result = backend.certify(root, route, proposal, remaining, timer)
            timing.stage("certificate_complete")
            for _ in range(result.solver_calls):
                episode.note_solver_call()
            for duration in result.certificate_durations:
                episode.note_candidate(duration)
            emit({"kind": "decision", "tick": tick, "route_cursor": cursor, "reason": result.reason,
                  "native_calls": result.solver_calls, "candidate_durations": result.certificate_durations})
            planned = copy(episode)
            if result.commands is not None:
                planned.commit_motion(result.commands, root_id, result.proof)
            else:
                backend.reject_pending()
                wait_available = dynamic and episode.motion == 0 and episode.waits < WAIT_CAP
                can_wait = result.reason in ("safety_refusal", "bounded_nonarrival") and wait_available
                wait = backend.wait_proof(root, WAIT_TICKS + STOP_TICKS, timer) if can_wait else None
                timer.remaining()
                if wait is None or not wait["admitted"]:
                    classification, reason = result.reason, "no_admitted_motion"
                    timing.finish_without_motion(classification)
                    break
                planned.commit_wait(root_id, wait)
        except (DecisionTimeout, ValueError, OSError) as error:
            backend.reject_pending()
            classification, reason = "technical_censor", f"{type(error).__name__}: {error}"
            timing.finish_without_motion(classification)
            break

        if result.commands is not None:
            try:
                backend.advance(result.commands, segment="motion", on_send=lambda: timing.stage("command_sent"),
                                on_applied=timing.applied)
            except DecisionTimeout as error:
                if backend.native_tick != tick:
                    raise
                backend.reject_pending()
                classification, reason = "technical_censor", f"{type(error).__name__}: {error}"
                timing.finish_without_motion(classification)
                break
            emit({"kind": "motion", "tick": tick, "end_tick": planned.tick, "proof": result.proof})
        else:
            timing.finish_without_motion("wait")
            backend.advance(stopped[:WAIT_TICKS], segment="wait")
            emit({"kind": "wait", "tick": tick, "end_tick": planned.tick, "proof": wait})
        episode = planned

    assert episode.stop_ticks(backend.native_tick) == STOP_TICKS
    backend.advance(stopped, segment="complete_stop")
    terminal = backend.measure(DecisionBudget(clock=timing.seconds))
    episode.finish(terminal["native_tick"])
    if classification != "technical_censor" and stopped_goal(terminal["body"], terminal["velocity"], task):
        classification = "strict_arrival"
    outcome = {"execution": "captured", "classification": classification, "termination": reason,
               "decisions": episode.decisions, "motion_ticks": episode.motion, "waits": episode.waits,
               "stop_ticks": STOP_TICKS, "vehicle_steps": episode.tick}
    emit({"kind": "terminal", **outcome})
    return {**outcome, **timing.readout(observation_complete=classification != "technical_censor")}
