"""Keep SCCR-CP control memory tied to the commands applied by the common plant."""

from copy import deepcopy
import math

from experiments.v2907_sccr_direct_pair.stationary import bind_zero_history, validate_root


class SCCRCommandMemory:
    def __init__(self, controller):
        self._committed = controller
        self._candidate = None
        self._root = None
        self._last_origin = -1

    def previous_action(self):
        if self._candidate is not None:
            raise ValueError("Resolve the current SCCR proposal before reading the previous action")
        return self._committed.previous_action()

    def memory(self):
        return self._committed.memory()

    def propose(self, record):
        self.previous_action()
        origin = self._committed.expected_native
        if origin <= self._last_origin:
            raise ValueError("An SCCR proposal was already made at this measured origin")
        self._last_origin = origin
        trial = deepcopy(self._committed)
        if trial.outer is not None:
            # The inherited closure captures the original controller's objects.
            outer, leaf = trial.outer, trial.leaf
            outer._phase14_targets = lambda: [outer, leaf]
        try:
            proposal = trial.propose(record, episode_id=trial.episode_id)
        except Exception:
            self._committed.poisoned = True
            raise
        self._committed.path_digest = trial.path_digest
        self._candidate = trial
        self._root = deepcopy(record["receipt"]["packet"])
        return deepcopy(proposal)

    def _check_candidate(self, token):
        self._committed.alive()
        if self._candidate is None or token != self._candidate.pending["token"]:
            raise ValueError("Unknown SCCR proposal token")
        return self._candidate.pending

    def reject(self, root, token, journal):
        """Discard a proposal while the plant is still at its measured origin."""
        pending = self._check_candidate(token)
        tick = pending["origin_native"]
        validate_root(root, tick)
        if (len(journal) != tick or root["body"] != self._root["body"]
                or root["sim_time"] != self._root["sim_time"]):
            raise ValueError("SCCR proposal rejection requires the unchanged measured origin")
        self._candidate.close()
        self._candidate = self._root = None

    def commit_motion(self, end, token, journal):
        """Commit the original controller transition after its five actual steps."""
        try:
            pending = self._check_candidate(token)
            first = pending["origin_native"]
            last = first + 5
            candidate = self._candidate
            validate_root(end, last)
            if len(journal) != last:
                raise ValueError("SCCR motion requires a complete applied command prefix")
            applied = []
            previous_time = 0.
            for tick, row in enumerate(journal[first:last], first):
                if (type(row) is not list or len(row) != 6 or row[5] is not False
                        or any(type(value) not in (int, float) or not math.isfinite(value) for value in row[:5])
                        or row[0] < previous_time
                        or [row[1], row[2], row[5]] != pending["request"]):
                    raise ValueError("SCCR proposal and applied journal differ")
                applied.append({"episode_id": candidate.episode_id, "before_native": tick,
                                "request": pending["request"].copy(), "applied": True})
                previous_time = row[0]
            result = candidate.commit(end, episode_id=candidate.episode_id, token=token, applied_rows=applied)
        except Exception:
            self._committed.poisoned = True
            raise
        self._committed.close()
        self._committed = candidate
        self._candidate = self._root = None
        return result

    def advance_stationary(self, kind, start, end, journal, *, authorized_advance):
        self.previous_action()
        return bind_zero_history(self._committed, kind, start, end, journal,
                                 authorized_advance=authorized_advance)

    def close(self):
        if self._candidate is not None:
            self._candidate.close()
        self._committed.close()
