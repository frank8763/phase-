"""Run the original independent stop audit and check the complete public strip."""
import json
from pathlib import Path
import sys
from types import ModuleType

import numpy as np

from dispatch import EXP, HERE, PRIOR, load


def audit(drive, key):
    # Bind the audit's two imports, then restore ordinary module lookup before verification.
    assert "run" not in sys.modules
    capture = load(HERE / "run.py", "phase_v2732_capture_binding")
    strip = json.loads((PRIOR / key / "PUBLIC_STRIP.json").read_bytes())
    adapter = ModuleType("run")
    adapter.certificate_modules = capture.certificate_modules
    adapter.stop_authority = lambda model, setup, modules: capture.authority(model, setup, modules, strip)
    sys.modules["run"] = adapter
    try:
        verifier = load(EXP / "v2708_north_stationary_full_stop/audit_stop.py", "phase_v2732_stop_audit")
    finally:
        del sys.modules["run"]

    vehicle = drive / "vehicle"
    actor = json.loads((vehicle / "SETUP.json").read_bytes())["actor"]
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as trace:
        centers = trace["mocap_pos"][:, actor["mocap_id"], :2]
    assert np.all(centers >= strip["lo_xy"]) and np.all(centers <= strip["hi_xy"])
    initial = load(EXP / "v2385_shifted_certificates_attribution/screen.py").actor_at(actor, np.array([0.]))
    assert np.all(initial >= strip["lo_xy"]) and np.all(initial <= strip["hi_xy"])
    verifier.STRIP = (strip["lo_xy"][1], strip["hi_xy"][1])
    verifier.audit(drive, key)


if __name__ == "__main__":
    audit(Path(sys.argv[1]), sys.argv[2])
