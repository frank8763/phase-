"""Common deadline and retained brake authority at the controller boundary."""

from dataclasses import dataclass
import math
import os
import signal
import subprocess
import time

STOP_TICKS = 2200
DECISION_SECONDS = 60.
PREDICTION_FLOOR_M = 0.24353421020226934
ACTUAL_FLOOR_M = .15


class DecisionTimeout(TimeoutError):
    pass


class DecisionBudget:
    """One monotonic budget across all proposals and certificates."""

    def __init__(self, clock=time.monotonic, seconds=DECISION_SECONDS):
        if not math.isfinite(seconds) or not 0 < seconds <= DECISION_SECONDS:
            raise ValueError("Invalid decision time allowance")
        self.clock = clock
        self.deadline = clock() + seconds

    def remaining(self):
        seconds = self.deadline - self.clock()
        if seconds <= 0.:
            raise DecisionTimeout("Decision deadline expired")
        return seconds

    def worker(self, argv, *, data=None):
        """Bound a separate, data-only decision worker and kill its process group on timeout.

        The caller owns the plant. Worker input excludes physical authority.
        The captured reply must still be matched to the parent tick and proof.
        """
        self.remaining()
        with subprocess.Popen(
            argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, start_new_session=True,
        ) as process:
            try:
                stdout, stderr = process.communicate(data, timeout=self.remaining())
            except (subprocess.TimeoutExpired, DecisionTimeout) as error:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=2.)
                raise DecisionTimeout("Decision worker exceeded deadline") from error
            self.remaining()
            if process.returncode:
                raise subprocess.CalledProcessError(process.returncode, argv, stdout, stderr)
            return stdout


@dataclass(frozen=True)
class BrakeAuthority:
    start_tick: int
    end_tick: int
    root_sha256: str

    @classmethod
    def from_proof(cls, *, decision_tick, motion_ticks, end_tick, root_sha256, proof, dynamic):
        if any(type(value) is not int or value < 0 for value in (decision_tick, motion_ticks, end_tick)):
            raise ValueError("Bad motion/stop clock")
        start = decision_tick + motion_ticks
        if end_tick - start != STOP_TICKS:
            raise ValueError("Uncertified or incomplete brake horizon")
        if proof["native"] != decision_tick or proof["predicted_steps"] != end_tick - decision_tick:
            raise ValueError("Proof clock or predicted horizon mismatch")
        bounds = [proof["static_lower_m"]]
        if dynamic:
            bounds.append(proof["actor_lower_m"])
        if (proof["admitted"] is not True or proof["legal"] is not True
                or not all(math.isfinite(value) and value >= PREDICTION_FLOOR_M for value in bounds)):
            raise ValueError("Brake proof does not meet the common prediction gate")
        if len(root_sha256) != 64 or any(ch not in "0123456789abcdef" for ch in root_sha256):
            raise ValueError("Bad brake root identity")
        return cls(start, end_tick, root_sha256)

    def remaining(self, current_tick, certified_root_sha256):
        if (certified_root_sha256 != self.root_sha256 or type(current_tick) is not int
                or not self.start_tick <= current_tick < self.end_tick):
            raise ValueError("Brake certificate is stale, unstarted, or complete")
        return self.end_tick - current_tick


def finish_decision(budget, reply, backup, tick, backup_root, decision_root, *, dynamic):
    """Discard expired replies while returning the live coverage of the retained brake."""
    try:
        budget.remaining()
    except DecisionTimeout:
        reply = None
    if reply is None:
        return {"action": "retained_brake", "remaining_ticks": backup.remaining(tick, backup_root)}
    if reply["decision_tick"] != tick or reply["decision_root_sha256"] != decision_root:
        raise ValueError("Decision reply bound to a different root")
    authority = BrakeAuthority.from_proof(
        decision_tick=tick, motion_ticks=reply["motion_ticks"],
        end_tick=reply["end_tick"], root_sha256=decision_root,
        proof=reply["proof"], dynamic=dynamic,
    )
    return {"action": "candidate", "reply": reply, "brake": authority}
