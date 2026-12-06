"""Reconstruct all MPPI gates from the sealed native reply journal."""
import math
from pathlib import Path
import sys

import numpy as np

from dispatch import EXP, HERE, load


if __name__ == "__main__":
    worker = load(HERE / "run.py", "v2651_reverse_worker")
    original = worker.original_worker()
    audit = original.import_scoped(original.PARENT, "audit.py", "v2651_reference_audit")
    drive = Path(sys.argv[1])
    worker.configure(audit.runner, original)
    audit.main(drive)
    with np.load(drive / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as tape:
        poses = audit.runner.committed.shared.poses(tape["qpos"])
    before = poses[worker.ROOT_NATIVE - 1]
    direction = np.asarray([math.cos(before[2]), math.sin(before[2])])
    displacement = float((poses[-1, :2] - before[:2]) @ direction)
    motion = len(poses) == worker.ROOT_NATIVE + worker.MOTION + worker.STOP
    assert motion or len(poses) == worker.ROOT_NATIVE
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    raw = base.read(drive / "NATIVE_MPPI_TRIALS.json")
    base.record.save(drive / "MATCHED_REVERSE_AUDIT.json", base.record.transport.encoded({
        "passed": True, "attempts": len(raw), "max_attempts": worker.LIMIT, "root_native": worker.ROOT_NATIVE,
        "actual_native": len(poses), "reverse_action_executed": motion, "displacement_along_heading_m": displacement,
        "measured_reverse_progress": bool(motion and displacement < -.01), "new_formal_assignments": 0}))
