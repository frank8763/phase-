"""Keep full physical prefix equality while comparing commands without host clocks."""
import gzip
import json

import numpy as np

from dispatch import DRIVE, EXP, FAILED, load


old = load(EXP / FAILED.name / "static_policy.py", "phase_v2690_frozen_continuation")
frozen_reference = old.frozen_reference
observation_hash = old.observation_hash
capture_policy = old.capture_policy
live_query = old.live_query


def command_values(rows):
    return [row[1:] for row in rows]


def match_prefix(vehicle, journal):
    assert journal.read_bytes() == (DRIVE / "SIGNED_BLOCKS.jsonl").read_bytes()
    folder = DRIVE / "vehicle"
    with np.load(folder / "NATIVE_TRACE.npz", allow_pickle=False) as archived:
        for name in archived.files:
            observed = vehicle.trace[name][:vehicle.count] if hasattr(vehicle, "trace") else np.asarray([row[name] for row in vehicle.rows])
            assert np.array_equal(archived[name], observed), name
    with gzip.open(folder / "SENSORS.json.gz", "rt") as stream:
        assert vehicle.sensor_rows == json.load(stream)
    original = json.loads((folder / "BODY_COMMANDS.json").read_text())
    observed = json.loads(json.dumps(vehicle.commands[:vehicle.count]))
    assert command_values(original) == command_values(observed)
    if hasattr(vehicle, "contacts"):
        with gzip.open(folder / "CONTACTS.json.gz", "rt") as stream:
            assert json.load(stream) == json.loads(json.dumps(vehicle.contacts))


old.match_prefix = match_prefix
execute = old.execute
