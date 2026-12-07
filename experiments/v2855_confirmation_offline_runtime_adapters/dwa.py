"""Bind the curvature-aligned DWA configuration to the forward V2644 entry."""

import hashlib
import json
from types import SimpleNamespace


def forward_query(entry, reference, config_path, config_sha256, manifest, view, task):
    """Call the established entry with its original forward sample mask."""
    raw = config_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != config_sha256:
        raise ValueError("Frozen DWA configuration changed")
    config = json.loads(raw)
    if config["min_speed"] != 0. or config["maximum_curvature"] != 1 / 1.32:
        raise ValueError("DWA configuration violates the registered forward domain")

    # V2644 calls driver.DWA(manifest), then reference.bind. Keep all its
    # public route, subgoal, cost and sample handling. The bound config is
    # reloaded for each call and the signed branch is never selected.
    def solver(source):
        if source is not manifest:
            raise ValueError("DWA source manifest substitution")
        return SimpleNamespace(reference=reference, config=config)

    return entry.dwa(SimpleNamespace(DWA=solver), view, task, manifest, signed=False)
