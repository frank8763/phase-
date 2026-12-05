"""Check the V2282 stopped request, then reuse its frozen drive runtime."""
import argparse
from collections import deque
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

from build import BINARY, OUT, ROOT, sha

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "experiments/v2282_paired_long_horizon"))
import route_pilot as pilot  # noqa: E402

BASELINE = pilot.OUT
ROUTE = BASELINE / "PUBLIC_ROUTE.json"
JOURNAL = BASELINE / "drive/REPLIES.jsonl"


def saved_frame():
    recent = deque(maxlen=20)
    with JOURNAL.open() as source:
        for line in source:
            row = json.loads(line)
            if row["command"] != [0.0, 0.0] or (
                recent and row["native_tick"] != recent[-1]["native_tick"] + 5
            ):
                recent.clear()
            if row["command"] == [0.0, 0.0]:
                recent.append(row)
            if len(recent) == recent.maxlen:
                return recent[0]
    raise RuntimeError("NO_CONTIGUOUS_SAVED_ZERO_COMMANDS")


def regression(variant):
    if variant == "registered":
        pilot.BRIDGE = BINARY
    route = json.loads(ROUTE.read_text())
    frame = saved_frame()
    receipt = {field: frame[field] for field in ("body", "scan")}
    assert pilot.Solver.frontend_digest(receipt) == frame["receipt_sha256"]
    task = pilot.task_definition()
    tick = frame["native_tick"]
    solver = pilot.Solver(route["path"])
    try:
        request = dict(
            receipt, schema="PHASE_CURRENT_SOLVER_INPUT_V1", run_id="v2282-rpp-route-common-02",
            method="RPP", native_tick=tick, sim_time=0.01 * tick,
            goal_xy=task["goal_xy"], public_route=solver.path[:, :2].tolist(),
            # The frozen frontend consumes body/scan only. The receipt didn't
            # log actuator state or memory, so leave those fields empty here.
            steering=[], controller_memory={},
            measurement_source_packet_sha256=frame["receipt_sha256"],
            motion_class_prior_only=True, physical_authority=False,
        )
        grid = solver.frontend.build(request)
        pose = np.ascontiguousarray(grid["rear_pose_speed"], dtype=np.float64)
        cells = np.ascontiguousarray(grid["cells"], dtype=np.uint8)
        foot = np.ascontiguousarray(grid["footprint_xy"], dtype=np.float64)
        assert hashlib.sha256(cells.tobytes()).hexdigest() == frame["costmap_sha256"]
        assert pose.tolist() == frame["rear_pose"]
        command = np.full(2, np.nan)
        status = solver.lib.phase_rpp_solve(
            solver.handle, tick, pose.ctypes.data_as(solver.double),
            solver.path.ctypes.data_as(solver.double), len(solver.path),
            cells.ctypes.data_as(solver.byte), grid["width"], grid["height"],
            grid["resolution"], *grid["origin"], foot.ctypes.data_as(solver.double),
            len(foot), command.ctypes.data_as(solver.double),
        )
        v, w = (float(value) if math.isfinite(value) else None for value in command)
        forward = status == 0 and v is not None and w is not None and (
            0.005 <= v <= 0.1 and abs(w) <= v / 1.32 + 1e-12
        )
        report = {
            "variant": variant, "tick": tick, "command": [v, w],
            "reproduces_saved_output": status == 0 and command.tolist() == frame["command"],
            "forward_command_in_domain": forward, "status": status,
            "error": solver.error() if status else None,
            "bridge_sha256": sha(pilot.BRIDGE), "route_sha256": sha(ROUTE),
            "receipt_sha256": frame["receipt_sha256"], "costmap_sha256": frame["costmap_sha256"],
            "baseline_journal_sha256": sha(JOURNAL), "physics_steps": 0,
        }
        with (OUT / f"REGRESSION_{variant.upper()}.json").open("x") as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
        print(json.dumps(report))
        return 0 if (forward if variant == "registered" else report["reproduces_saved_output"]) else 1
    finally:
        solver.close()


def drive(entry_only):
    baseline = json.loads((OUT / "REGRESSION_ORIGINAL.json").read_text())
    registered = json.loads((OUT / "REGRESSION_REGISTERED.json").read_text())
    assert baseline["bridge_sha256"] == sha(pilot.BRIDGE)
    assert registered["bridge_sha256"] == sha(BINARY)
    assert baseline["reproduces_saved_output"] and registered["forward_command_in_domain"]
    for key in ("tick", "route_sha256", "receipt_sha256", "costmap_sha256", "baseline_journal_sha256"):
        assert baseline[key] == registered[key]
    assert registered["baseline_journal_sha256"] == sha(JOURNAL)
    remote = json.loads((OUT / "SOURCE_READBACK.json").read_text())
    for path in (BINARY, ROUTE, Path(__file__), OUT / "BUILD_RESULT.json"):
        assert remote["files"][str(path.relative_to(ROOT))] == sha(path)
    pilot.OUT, pilot.BRIDGE = OUT, BINARY
    return pilot.run(OUT / ("entry" if entry_only else "drive"), ROUTE, entry_only)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("original", "registered", "entry", "drive"))
    stage = parser.parse_args().stage
    assert os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    locks = [ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock",
             ROOT / "runs/v648_static_unknown/execution.lock"]
    with locks[0].open("rb") as owner, locks[1].open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if stage in ("original", "registered"):
            return regression(stage)
        return drive(stage == "entry")


if __name__ == "__main__":
    raise SystemExit(main())
