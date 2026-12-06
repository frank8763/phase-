"""Independently verify the full tape and quantify motion along the initial heading."""
from pathlib import Path
import math
import sys

import numpy as np

from dispatch import HERE, load


if __name__ == "__main__":
    worker = load(HERE / "run.py", "v2645_physical_worker")
    audit = worker.import_scoped(worker.PARENT, "audit.py", "v2645_reference_audit")
    drive = Path(sys.argv[1])
    worker.configure(audit.runner, drive.parent.name)
    audit.main(drive)
    base = load(worker.EXP / "v2323_global_static_pair/dispatch.py")
    with np.load(drive / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as tape:
        poses = audit.runner.committed.shared.poses(tape["qpos"])
    before = poses[worker.APPROACH - 1]
    direction = np.asarray([math.cos(before[2]), math.sin(before[2])])
    displacement = float((poses[-1, :2] - before[:2]) @ direction)
    with_motion = len(poses) == worker.APPROACH + worker.DURATION + worker.STOP
    assert with_motion or len(poses) == worker.APPROACH
    base.record.save(drive / "MATCHED_REVERSE_AUDIT.json", base.record.transport.encoded({
        "passed": True, "method": worker.ARMS[drive.parent.name], "root_native": worker.APPROACH,
        "actual_native": len(poses), "reverse_action_executed": with_motion, "displacement_along_heading_m": displacement,
        "measured_reverse_progress": bool(with_motion and displacement < -.01), "new_formal_assignments": 0}))
