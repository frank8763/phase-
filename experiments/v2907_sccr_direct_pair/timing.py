"""Parent-clock records for the first measured response and each attempt."""

import math
from time import monotonic_ns

from experiments.v2907_sccr_direct_pair.metrics import STAGE_ORDER, first_reaction


class ReactionTrace:
    """Record the first departure window, including attempts before release."""

    def __init__(self, clock=monotonic_ns):
        self.clock = clock
        self.attempts = []
        self.applied = None

    def _append(self, event):
        events = self.attempts[-1]["events"]
        previous = events[-1] if events else next(
            (trial["events"][-1] for trial in reversed(self.attempts[:-1])), None)
        now = self.clock()
        if type(now) is not int or now < 0 or (previous is not None and now < previous["monotonic_ns"]):
            raise ValueError("Reaction clock ran backward")
        events.append({"event": event, "native_tick": self.attempts[-1]["origin_native"],
                       "monotonic_ns": now})

    def begin(self, origin_native):
        if (self.applied is not None or type(origin_native) is not int or origin_native % 5
                or (not self.attempts and origin_native != 2200)
                or (self.attempts and (self.attempts[-1]["outcome"] != "wait"
                                       or origin_native != self.attempts[-1]["origin_native"] + 500))):
            raise ValueError("Reaction attempt is outside the first departure sequence")
        self.attempts.append({"origin_native": origin_native, "events": [], "outcome": None})
        self._append("sensor_start")

    def stage(self, name):
        attempt = self.attempts[-1]
        if (attempt["outcome"] is not None or len(attempt["events"]) >= len(STAGE_ORDER) - 1
                or name != STAGE_ORDER[len(attempt["events"])]):
            raise ValueError("Reaction stages must be recorded in causal order")
        self._append(name)

    def finish_without_motion(self, outcome):
        attempt = self.attempts[-1]
        if (outcome not in ("wait", "safety_refusal", "bounded_nonarrival", "technical_censor")
                or attempt["outcome"] is not None or attempt["events"][-1]["event"] == "command_sent"):
            raise ValueError("Invalid departure attempt outcome")
        attempt["outcome"] = outcome

    def apply(self, *, measured_count, journal):
        """Call after the first normal physical step was recorded by the plant."""
        attempt = self.attempts[-1]
        tick = attempt["origin_native"]
        queued = [row["event"] for row in attempt["events"]]
        if (attempt["outcome"] is not None or queued != list(STAGE_ORDER[:-1])
                or type(measured_count) is not int or measured_count != tick + 1
                or len(journal) != measured_count):
            raise ValueError("First applied command lacks a real same-origin journal row")
        row = journal[-1]
        if (type(row) is not list or len(row) != 6 or row[5] is not False
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in row[:5])
                or row[1] < .005 or row[1] > .1 or abs(row[2]) > row[1] / 1.32 + 1e-12):
            raise ValueError("First physical row is not a valid forward response")
        self._append("first_nonzero_applied")
        attempt["outcome"] = "applied"
        self.applied = row.copy()

    def readout(self, *, observation_complete):
        """Retain failed attempts and derive the complete or censored endpoint."""
        if not self.attempts:
            return {"attempts": [], "endpoint": None}
        current = self.attempts[-1]
        if observation_complete and current["outcome"] in (None, "technical_censor"):
            raise ValueError("An incomplete attempt cannot close the observation window")
        initial = self.attempts[0]["events"][0]
        events = [initial, *current["events"][1:]]
        return {"attempts": self.attempts, "applied_command": self.applied,
                "endpoint": first_reaction(events, observation_complete=observation_complete)}
