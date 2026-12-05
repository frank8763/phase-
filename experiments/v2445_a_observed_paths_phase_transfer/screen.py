"""Screen seven registered actor phases against the two measured A paths."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from dispatch import CASES, OUT, ROOT, WAVE


PHASE_OFFSETS_S = (-6, -4, -2, 0, 2, 4, 6)
FLOOR = .24353421020226934


def evaluate(drive):
    vehicle = ROOT / drive / "vehicle"
    actor = json.loads((vehicle / "SETUP.json").read_text())["actor"]
    with np.load(vehicle / "NATIVE_TRACE.npz", allow_pickle=False) as record:
        q = record["qpos"]
        time = record["time"]
        observed = record["mocap_pos"][:, 0, :2]
    yaw = np.arctan2(2*(q[:, 3]*q[:, 6]+q[:, 4]*q[:, 5]), 1-2*(q[:, 5]**2+q[:, 6]**2))
    cos, sin = np.cos(yaw), np.sin(yaw)
    rows = []
    for offset in PHASE_OFFSETS_S:
        t = actor["omega_rad_s"]*(time+offset)+actor["phase_rad"]
        xy = np.asarray(actor["anchor_xy"])+(actor["amplitude_m"]*np.sin(t))[:, None]*actor["axis_xy"]
        if not offset:
            assert np.max(abs(observed-xy)) <= 1e-7
        delta = xy-q[:, :2]
        bounds = abs(np.column_stack((cos*delta[:, 0]+sin*delta[:, 1], -sin*delta[:, 0]+cos*delta[:, 1])))-[.44,.375]
        clearance = (np.linalg.norm(np.maximum(bounds, 0.), axis=1) + np.minimum(bounds.max(axis=1), 0.)
                     - actor["radius_m"]-.002)
        witness = int(clearance.argmin())
        value = float(clearance[witness])
        rows.append({"phase_offset_s": offset, "sampled_clearance_m": value,
                     "worst_native": witness+1, "sampled_above_physical_floor": value >= .15,
                     "sampled_above_predictive_floor": value >= FLOOR})
    return {"archive": drive, "physical_states_read": len(q), "shifted_geometry": rows}


def main():
    assert os.sched_getaffinity(0) == {4}
    current = os.getpid()
    ticks = Path(f"/proc/{current}/stat").read_text().rsplit(")", 1)[1].split()[19]
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    with (OUT / "OWNED_CHILD").open("x") as stream:
        stream.write(f"{WAVE}-geometry {current} {ticks} {boot}\n")
    manifest = json.loads((OUT / "SOURCE_READBACK.json").read_text())
    assert all(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == sha for path, sha in manifest["files"].items())
    cases = [evaluate(path) for path in CASES.values()]
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"cases": cases, "new_physical_steps": 0, "new_formal_tasks": 0}, stream, allow_nan=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
