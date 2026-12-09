"""Bind SCCR action history to actually applied zero commands on the common plant."""

import math

from experiments.manual_four_lane.sccr_stop_transition import ZERO, digest


PHASE_STEPS = {"initial_prefix": 2200, "wait": 500, "complete_stop": 2200}


def validate_root(root, tick):
    if type(root["native_tick"]) is not int or root["native_tick"] != tick:
        raise ValueError("Measured root tick does not bind the stationary span")
    body = root["body"]
    stamp = root["sim_time"]
    if (type(stamp) not in (int, float) or not math.isfinite(stamp) or abs(stamp - .01 * tick) > 1e-8
            or type(body) is not list or len(body) != 5
            or any(type(value) not in (int, float) or not math.isfinite(value) for value in body)):
        raise ValueError("Invalid measured body or simulation clock")


def zero_history(episode_id, kind, start, end, journal):
    """Bind the complete span and the exact five-row SCCR previous-action prefix."""
    if not isinstance(episode_id, str) or not episode_id or kind not in PHASE_STEPS:
        raise ValueError("Unknown stationary episode or span")
    first = start["native_tick"]
    if type(first) is not int or first < 0 or first % 5 or (first == 0) != (kind == "initial_prefix"):
        raise ValueError("Invalid stationary span origin")
    last = first + PHASE_STEPS[kind]
    validate_root(start, first)
    validate_root(end, last)
    if len(journal) != last:
        raise ValueError("The real command journal must end at the measured span end")
    rows = journal[first:last]
    prior = None
    for row in rows:
        if (type(row) is not list or len(row) != 6
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in row[:5])
                or row[0] < 0 or (prior is not None and row[0] < prior)
                or row[1:3] != ZERO[:2] or row[5] is not False):
            raise ValueError("Stationary span has a nonzero, stale or inconsistent command record")
        prior = row[0]
    prefix = [{"episode_id": episode_id, "before_native": tick, "request": ZERO.copy(), "applied": True}
              for tick in range(last - 5, last)]
    evidence = {"episode_id": episode_id, "kind": kind, "origin_native": first, "end_native": last,
                "actual_zero_commands_sha256": digest(rows), "start_root_sha256": digest(start),
                "end_root_sha256": digest(end)}
    commit = {"token": digest(evidence), "origin_native": last - 5, "end_native": last,
              "applied_prefix_sha256": digest(prefix), "episode_id": episode_id}
    return {"evidence": evidence, "commit": commit, "applied_prefix": prefix}


def bind_zero_history(controller, kind, start, end, journal, *, authorized_advance):
    """Advance the applied-action clock with no unresolved SCCR proposal."""
    controller.alive()
    if authorized_advance is not True or controller.pending is not None:
        raise ValueError("Stationary transition lacks authority or a resolved proposal")
    if controller.expected_native != start["native_tick"]:
        raise ValueError("Stationary transition starts outside committed SCCR history")
    previous = controller.previous_commit
    if kind == "initial_prefix":
        if previous is not None or controller.leaf is not None or controller.previous_virtual != ZERO[:2]:
            raise ValueError("Stationary prefix requires authentic reset controller state")
    elif (previous is None or previous["end_native"] != controller.expected_native
          or previous["episode_id"] != controller.episode_id):
        raise ValueError("Stationary transition lacks preceding same-episode history")

    receipt = zero_history(controller.episode_id, kind, start, end, journal)
    controller.previous_virtual = ZERO[:2]
    controller.previous_commit = receipt["commit"].copy()
    controller.expected_native = end["native_tick"]
    return receipt
