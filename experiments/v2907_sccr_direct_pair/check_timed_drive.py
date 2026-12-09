"""Rehearse the timed episode with software steps and a deterministic clock."""

from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np

from experiments.v2855_confirmation_offline_runtime_adapters.budget import PREDICTION_FLOOR_M, STOP_TICKS
from experiments.v2884_confirmation_g3_episode_contract.drive import Proposal
from experiments.v2907_sccr_direct_pair.decision_timing import DecisionTiming
from experiments.v2907_sccr_direct_pair.timed_drive import execute


TASK = {"path": [[-.3, 0., 0.], [.7, 0., 0.]], "goal_xy": [1., 0.], "goal_yaw": 0.}


class SoftwareBackend:
    def __init__(self, *, wait=False, moves=1, late=None, motion_ticks=5):
        self.native_tick = self.now = 0
        self.journal = []
        self.wait = wait
        self.moves = moves
        self.late = late
        self.motion_ticks = motion_ticks
        self.segments = []
        self.timers = []
        self.rejected = 0

    def elapsed(self, seconds):
        self.now += int(seconds * 1e9)

    def root(self, at_goal=False):
        return {"native_tick": self.native_tick, "sim_time": self.native_tick * .01,
                "body": [float(at_goal), 0., 0., 0., 0.], "velocity": [0., 0.]}

    def proof(self, length, admitted=True):
        return {"native": self.native_tick, "predicted_steps": length, "admitted": admitted, "legal": True,
                "stopped": True, "actor_lower_m": PREDICTION_FLOOR_M, "static_lower_m": PREDICTION_FLOOR_M}

    def measure(self, budget):
        self.timers.append(("measure", self.native_tick, budget))
        self.elapsed(.25)
        return self.root()

    def prefix_proof(self, root, count, budget):
        assert self.native_tick == root["native_tick"] == 0 and count == 2 * STOP_TICKS
        assert self.timers[-1][-1] is budget
        return self.proof(count)

    def standalone(self, root, stopped, timer):
        assert self.timers[-1] == ("measure", root["native_tick"], timer)
        self.elapsed(1.)
        return self.proof(len(stopped)), self.root(at_goal=self.moves == 0)

    def propose(self, root, route, cursor, timer):
        assert self.timers[-1] == ("measure", root["native_tick"], timer)
        self.elapsed(61. if self.late == "proposal" else 2.)
        return self.wait and root["native_tick"] == STOP_TICKS

    def certify(self, root, route, proposal, remaining, timer):
        assert self.timers[-1] == ("measure", root["native_tick"], timer)
        self.elapsed(3.)
        if proposal:
            return Proposal("safety_refusal", 1, (5,))
        assert remaining >= self.motion_ticks
        commands = np.tile([.08, 0.], (self.motion_ticks, 1))
        return Proposal("forward", 1, (self.motion_ticks,), commands, self.proof(self.motion_ticks + STOP_TICKS))

    def wait_proof(self, root, count, timer):
        assert self.wait and root["native_tick"] == STOP_TICKS and count == 500 + STOP_TICKS
        assert self.timers[-1][-1] is timer
        return self.proof(count)

    def reject_pending(self):
        self.rejected += 1

    def advance(self, commands, *, segment, on_send=None, on_applied=None):
        if segment == "motion":
            assert on_send is not None and on_applied is not None
            if self.late == "dispatch":
                self.elapsed(61.)
            on_send()
            if self.late == "interrupted":
                raise RuntimeError("software fault after sending")
        else:
            assert on_send is on_applied is None and np.count_nonzero(commands) == 0
        self.segments.append((segment, len(commands)))
        for offset, (speed, yaw) in enumerate(commands):
            self.journal.append([self.native_tick * .01, float(speed), float(yaw), 0., 0., False])
            self.native_tick += 1
            if offset == 0 and on_applied is not None:
                self.elapsed(.125)
                on_applied(self.native_tick, self.journal)
        if segment == "motion":
            self.moves -= 1
        if segment == "wait":
            self.elapsed(.5)


def rehearsal(backend, method, *, dynamic=True):
    clock = DecisionTiming(lambda: backend.now)
    return execute(backend, TASK, method, dynamic, lambda row: None, timing=clock)


def main():
    assert os.sched_getaffinity(0) == {1}
    rear = SoftwareBackend(wait=True, motion_ticks=80)
    sccr = SoftwareBackend(wait=True, moves=25)
    for name, fake in (("RP-CCR", rear), ("SCCR-CP", sccr)):
        result = rehearsal(fake, name)
        assert fake.segments[:2] == [("initial_prefix", STOP_TICKS), ("wait", 500)]
        assert fake.segments[-1] == ("complete_stop", STOP_TICKS)
        assert result["classification"] == "bounded_nonarrival" and result["stop_ticks"] == STOP_TICKS
        trace = result["reaction"]
        assert trace["endpoint"] == {"observed": True, "restricted_seconds": 13.125, "applied_native_tick": 2700}
        assert [row["outcome"] for row in trace["attempts"]] == ["wait", "applied"]
        assert result["decision_timing"][-1]["outcome"] == "bounded_nonarrival"
        assert result["motion_ticks"] == (80 if name == "RP-CCR" else 125)
        assert result["decisions"] == (3 if name == "RP-CCR" else 27)

    for late in ("proposal", "dispatch"):
        fake = SoftwareBackend(late=late)
        result = rehearsal(fake, "SCCR-CP", dynamic=False)
        assert result["classification"] == "technical_censor" and result["motion_ticks"] == 0
        assert fake.segments == [("initial_prefix", STOP_TICKS), ("complete_stop", STOP_TICKS)]
        assert result["reaction"]["endpoint"]["restricted_seconds"] is None
        assert "command_sent" not in {item["event"] for item in result["decision_timing"][0]["events"]}

    interrupted = SoftwareBackend(late="interrupted")
    recorder = DecisionTiming(lambda: interrupted.now)
    try:
        execute(interrupted, TASK, "RP-CCR", False, lambda row: None, timing=recorder)
    except RuntimeError as error:
        assert str(error) == "software fault after sending"
    else:
        raise AssertionError("An interrupted dispatch was classified as complete")
    assert recorder.readout(observation_complete=False)["reaction"]["endpoint"]["restricted_seconds"] is None
    assert recorder.decisions[0]["events"][-1]["event"] == "command_sent"

    root = Path(__file__).resolve().parents[2]
    source = Path(__file__).resolve().parent
    print(json.dumps({
        "status": "PAIRED_EPISODE_CLOCK_AND_RETAINED_STOP_VERIFIED_OFFLINE",
        "scope": "two methods with software-only acquisition, proposals, certificates and apply receipts",
        "wait_then_motion_rehearsed_for_both_methods": True,
        "sccr_five_step_updates_beyond_24_decisions": 25,
        "expired_proposal_or_dispatch_used_full_retained_stop": 2,
        "interrupted_send_retained_as_missing": True,
        "actual_model_native_solver_and_vehicle_calls": 0,
        "heldout_outcomes_read": 0,
        "source_sha256": {str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest()
                          for path in (source / name for name in
                                       ("timed_drive.py", "decision_timing.py", "timing.py", Path(__file__).name))},
    }, indent=2))


if __name__ == "__main__":
    main()
