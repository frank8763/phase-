"""Use one parent clock for every timed decision and the first applied command."""

import math
from time import monotonic_ns

from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget, STOP_TICKS
from experiments.v2907_sccr_direct_pair.metrics import STAGE_ORDER
from experiments.v2907_sccr_direct_pair.timing import ReactionTrace


class DecisionTiming:
    def __init__(self, clock=monotonic_ns):
        self.clock = clock
        self.stamp = None
        self.reaction = ReactionTrace(clock=lambda: self.stamp)
        self.decisions = []

    def seconds(self):
        value = self.clock()
        if type(value) is not int or value < 0 or (self.stamp is not None and value < self.stamp):
            raise ValueError("The shared monotonic clock ran backward")
        self.stamp = value
        return value / 1e9

    def _record(self, name):
        current = self.decisions[-1]
        current["events"].append({"event": name, "native_tick": current["origin_native"], "monotonic_ns": self.stamp})

    def begin(self, tick):
        if (type(tick) is not int or tick < STOP_TICKS or tick % 5
                or (self.decisions and (self.decisions[-1]["outcome"] is None
                                        or tick <= self.decisions[-1]["origin_native"]))):
            raise ValueError("A timed decision requires a new measured origin")
        # The budget starts at the same clock sample as sensor acquisition.
        self.budget = DecisionBudget(clock=self.seconds)
        self.decisions.append({"origin_native": tick, "events": [], "outcome": None})
        if self.reaction.applied is None:
            self.reaction.begin(tick)
        self._record("sensor_start")
        return self.budget

    def stage(self, name):
        current = self.decisions[-1]
        position = len(current["events"])
        if current["outcome"] is not None or position >= len(STAGE_ORDER) - 1 or name != STAGE_ORDER[position]:
            raise ValueError("Timed decision events must follow the physical stage order")
        self.budget.remaining()
        if self.reaction.applied is None:
            self.reaction.stage(name)
        self._record(name)

    def applied(self, count, journal):
        current = self.decisions[-1]
        if (current["outcome"] is not None or current["events"][-1]["event"] != "command_sent"
                or count != current["origin_native"] + 1 or len(journal) != count):
            raise ValueError("No same-origin journal row for the sent command")
        row = journal[-1]
        if (type(row) is not list or len(row) != 6 or row[5] is not False
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in row[:5])
                or not .005 <= row[1] <= .1 or abs(row[2]) > row[1] / 1.32 + 1e-12):
            raise ValueError("The first applied row falls outside the forward vehicle command domain")
        self.seconds()
        if self.reaction.applied is None:
            self.reaction.apply(measured_count=count, journal=journal)
        self._record("first_nonzero_applied")
        current["outcome"] = "applied"

    def finish_without_motion(self, outcome):
        current = self.decisions[-1]
        sent = current["events"][-1]["event"] == "command_sent"
        if (current["outcome"] is not None
                or outcome not in ("wait", "safety_refusal", "bounded_nonarrival", "technical_censor")
                or (sent and outcome != "technical_censor")):
            raise ValueError("Invalid disposition for a decision without observed motion")
        if self.reaction.applied is None and not sent:
            self.reaction.finish_without_motion(outcome)
        current["outcome"] = outcome

    def readout(self, *, observation_complete):
        return {"reaction": self.reaction.readout(observation_complete=observation_complete),
                "decision_timing": self.decisions}
