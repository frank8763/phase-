"""Candidate SCCR handoff over a verified supervisor stop in one episode."""

import hashlib
import json
import math


STOP_STEPS = 2200
PHASE = 'FILTER_SEGMENT_COMPLETE_STOP'
ZERO = [0.0, 0.0, False]


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def completed_stop(episode_id, origin, end_packet, entries):
    """Verify every applied journal row, then describe the exact last prefix."""
    if not isinstance(episode_id, str) or not episode_id:
        raise ValueError('SCCR_STOP_EPISODE')
    end = end_packet['native_tick']
    body = end_packet['body']
    observed_time = end_packet['sim_time']
    if (type(origin) is not int or origin < 0 or origin % 5 or type(end) is not int
            or end != origin+STOP_STEPS or len(entries) != STOP_STEPS
            or not math.isfinite(observed_time) or abs(observed_time-.01*end) > 1e-8
            or len(body) != 5 or not all(type(x) in (int, float) and math.isfinite(x) for x in body)):
        raise ValueError('SCCR_STOP_INCOMPLETE_MEASURED_INTERVAL')
    for index, entry in enumerate(entries, origin):
        if (type(entry['before_native']) is not int or entry['before_native'] != index
                or entry['phase'] != PHASE or entry['applied'] is not True
                or entry['parked_target'] is not None or type(entry['request']) is not list
                or len(entry['request']) != len(ZERO) or entry['request'][:2] != ZERO[:2]
                or any(type(value) not in (int, float) for value in entry['request'][:2])
                or entry['request'][2] is not False):
            raise ValueError('SCCR_STOP_NONZERO_OR_UNCONFIRMED_ROW')
    prefix = [dict(episode_id=episode_id,before_native=row['before_native'],
                   request=row['request'].copy(),applied=True) for row in entries[-5:]]
    evidence = dict(episode_id=episode_id, origin_native=origin, end_native=end,
                    actual_stop_rows_sha256=digest(entries), measured_packet_sha256=digest(end_packet))
    commit = dict(token=digest(evidence),origin_native=end-5,end_native=end,
                  applied_prefix_sha256=digest(prefix),episode_id=episode_id)
    return dict(evidence=evidence,commit=commit,applied_prefix=prefix)


def resume(controller, origin, end_packet, entries, *, original_stopped_verified):
    """Keep the learned controller and motor history, advance applied-action time."""
    controller.alive()
    if (original_stopped_verified is not True or controller.pending is not None
            or controller.expected_native != origin or controller.leaf is None
            or controller.previous_commit is None
            or controller.previous_commit.get('episode_id') != controller.episode_id
            or controller.previous_commit.get('end_native') != origin):
        raise ValueError('SCCR_STOP_REQUIRES_SAME_EPISODE_COMMITTED_CONTROLLER')
    evidence = completed_stop(controller.episode_id, origin, end_packet, entries)
    # The supervisor applied the verified zero prefix. Recovery stage/timer,
    # integrators and the existing learned controller stay exactly in place.
    controller.previous_virtual = [0.0, 0.0]
    controller.previous_commit = evidence['commit'].copy()
    controller.expected_native = end_packet['native_tick']
    return dict(**evidence,previous_action=controller.previous_action())
