"""Rehearse native safety and response readouts with verified development logs."""

from hashlib import sha256
import gzip
import json
import os
from pathlib import Path

import numpy as np

from experiments.v2907_sccr_direct_pair.native_readout import read_native


ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "runs/v2903_confirmation_g3_d102_dynamic_b_mppi/drive"
PAIR = ROOT / "runs/v2907_sccr_direct_pair"


def verify_public():
    source = json.loads((PAIR / "TIMING_CHECK.json").read_bytes())["sha256"]
    paths = [PUBLIC / name for name in ("vehicle/NATIVE_TRACE.npz", "vehicle/BODY_COMMANDS.json",
                                      "vehicle/CONTACTS.json.gz", "RESULT.json", "CAUSAL_AUDIT.json", "REPLAY.json")]
    hashes = {str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest() for path in paths}
    for path in paths[1], paths[3]:
        name = str(path.relative_to(ROOT))
        assert hashes[name] == source[name]
    trace, commands, contacts, terminal, audit, replay = paths
    commands = json.loads(commands.read_bytes())
    contacts = json.loads(gzip.decompress(contacts.read_bytes()))
    terminal = json.loads(terminal.read_bytes())
    audit = json.loads(audit.read_bytes())
    replay = json.loads(replay.read_bytes())
    with np.load(trace, allow_pickle=False) as native:
        result = read_native(native, commands, contacts, terminal, causal_audit=audit)
        assert result["minimum_observed_native_clearance_m"] == terminal["minimum_clearance_m"]
        assert result["exposure_native_steps"] == result["clearance_observed_native_steps"] == replay["replay_native"]
        assert result["contact_observed_native_steps"] == replay["replay_native"]
        assert result["retained_stop_verified"] and result["observed_safety_event"] is False
        assert result["adverse_contact_events_including_reset"] == terminal["bad_contacts"]
        applied = result["first_applied_native_tick"]
        if applied is not None:
            speeds = np.hypot(*(native["qvel"][applied:, :2].T))
            reaches = np.flatnonzero(np.convolve(speeds >= .03, np.ones(5, dtype=int), mode="valid") == 5)
            assert result["vehicle_response"] == (
                {"onset_ticks": int(reaches[0]) + 1, "confirmed_ticks": int(reaches[0]) + 5}
                if len(reaches) else None
            )
        try:
            read_native(native, commands, contacts, terminal, causal_audit={**audit, "complete_stop_ticks": 2199})
        except ValueError as error:
            assert "independent full-stop audit" in str(error)
        else:
            raise AssertionError("Incomplete stopping evidence was accepted")
    return hashes


def verify_partial():
    trace = {"time": [.01], "qvel": [[0., 0.]], "clearance": [.3]}
    commands = [[0., 0., 0., 0., 0., False]]
    technical = {"classification": "technical_censor"}
    no_event = read_native(trace, commands, [[], []], technical)
    assert no_event["observed_safety_event"] is None and no_event["retained_stop_verified"] is None

    contacts = [[], [], [[1, 2, "robot_obstacle_contact", -.001]]]
    failure = read_native(trace, commands, contacts, technical, failed_native_tick=2, failed_clearance_m=.149)
    assert failure["observed_safety_event"] is True
    assert failure["obstacle_contact_events_including_reset"] == failure["adverse_contact_events_including_reset"] == 1
    assert failure["native_steps_below_measured_floor"] == 1
    assert failure["exposure_native_steps"] == failure["contact_observed_native_steps"] == 2
    assert failure["retained_stop_verified"] is None

    unmeasured = read_native(trace, commands, contacts, technical, failed_native_tick=2)
    assert unmeasured["observed_safety_event"] is True
    assert unmeasured["clearance_observed_native_steps"] == 1 and unmeasured["exposure_native_steps"] == 2
    try:
        read_native({**trace, "time": [.02]}, commands, contacts, technical, failed_native_tick=2)
    except ValueError as error:
        assert "applied command clock" in str(error)
    else:
        raise AssertionError("An offset native clock was accepted")


def main():
    assert os.sched_getaffinity(0) == {6}
    hashes = verify_public()
    verify_partial()
    sources = [Path(__file__).resolve().with_name(name) for name in ("native_readout.py", "check_native_readout.py", "metrics.py")]
    print(json.dumps({
        "status": "NATIVE_SAFETY_AND_RESPONSE_READOUT_VERIFIED_OFFLINE",
        "scope": "one independently audited G3 development tape and synthetic interrupted tapes",
        "verified_public_development_tapes": 1,
        "synthetic_false_clear_and_interrupted_event_checks": 3,
        "invalid_clock_and_stop_receipts_rejected": 2,
        "input_sha256": hashes,
        "source_sha256": {str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest() for path in sources},
        "new_model_or_vehicle_calls": 0,
        "holdout_outcomes_read": 0,
        "online_v2907_qualification": False,
    }, indent=2))


if __name__ == "__main__":
    main()
