"""Rebuild the public costmap for the exact vertical-offset dynamic layout."""
import gzip
import hashlib
import json
import math
import os
import sys

import numpy as np

from dispatch import EXP, GEOMETRY, OUT, PARENT, ROOT, ROOTS, load


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def grid_worker():
    path = EXP / "v2643_staggered_common_public_grid"
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(path / "dispatch.py")
        return load(path / "screen.py", "v2663_verified_raster")
    finally:
        sys.modules["dispatch"] = previous


def phase_frontends(worker, phase, tick, task, target, output):
    original = worker.ORIGINAL
    source = PARENT / f"{phase}-rp-ccr/drive/vehicle"
    with gzip.open(source / "SENSORS.json.gz", "rt") as stream:
        packet = json.load(stream)[-1]
    with np.load(source / "NATIVE_TRACE.npz", allow_pickle=False) as archive:
        q, qv = archive["qpos"][-1], archive["qvel"][-1]
        assert len(archive["time"]) == tick and packet["time"] == archive["time"][-1]
    yaw = math.atan2(2. * (q[3]*q[6] + q[4]*q[5]), 1. - 2. * (q[5]**2 + q[6]**2))
    state = [float(q[0]), float(q[1]), yaw, float(qv[0]*math.cos(yaw) + qv[1]*math.sin(yaw)), float(qv[5])]
    assert packet["native_tick"] == tick and packet["xy"] == state[:2]
    assert abs(math.remainder(yaw - packet["yaw"], math.tau)) < 2e-7
    scan = {name: packet[name] for name in ("native_tick", "time", "xy", "yaw", "ranges")}
    packet_digest = hashlib.sha256(json.dumps({"body": state, "scan": scan}, sort_keys=True,
                                             separators=(",", ":")).encode()).hexdigest()
    outcome = {}
    for method, path in (("RPP", worker.RPP), ("MPPI", worker.MPPI)):
        frontend = load(path, f"v2663_{phase}_{method}")
        request = {"schema": "PHASE_CURRENT_SOLVER_INPUT_V1", "run_id": f"v2663-{phase}-{method}",
                   "method": method, "native_tick": tick, "sim_time": scan["time"],
                   "body": state, "scan": scan, "steering": [], "controller_memory": {}, "goal_xy": task["goal_xy"],
                   "public_route": [point[:2] for point in task["path"]],
                   "measurement_source_packet_sha256": packet_digest, "motion_class_prior_only": True,
                   "physical_authority": False}
        results = []
        for grid in (original, target):
            frontend.PUBLIC = grid
            instance = frontend.Frontend(np, public_sha256=digest(grid), parameter_sha256=digest(frontend.PARAMS))
            value = instance.build(request)
            assert value["public_map_sha256"] == digest(grid)
            assert value["source_receipt_packet_sha256"] == packet_digest
            results.append(value)
        legacy, actual = results
        for name in ("origin", "scan_marked_cells", "footprint_xy", "parameter_sha256"):
            assert legacy[name] == actual[name], name
        cells = np.asarray(actual["cells"], dtype=np.uint8)
        outcome[method] = {"correct_costmap_sha256": hashlib.sha256(cells.tobytes()).hexdigest(),
                           "public_map_sha256": actual["public_map_sha256"],
                           "changed_costmap_cells": int(np.count_nonzero(np.asarray(legacy["cells"]) != cells)),
                           "same_scan_marked_cells": len(actual["scan_marked_cells"]),
                           "parameter_sha256": actual["parameter_sha256"], "native_tick": tick}
        (output / f"{phase}-{method}-ROOT_COSTMAP.json").write_text(
            json.dumps(actual, separators=(",", ":")) + "\n")
    return outcome


def main():
    assert os.sched_getaffinity(0) == {4} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    for file, sha in read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert digest(ROOT / file) == sha, file
    worker = grid_worker()
    template = read(worker.ORIGINAL)
    source = ROOT / template["source"]
    assert digest(source) == template["source_sha256"]
    old_cells = worker.occupancy(read(source), template)
    assert np.array_equal(old_cells.astype(int).ravel() * 100, template["data"])
    east, west = [read(PARENT / f"{phase}-rp-ccr/drive/vehicle/SETUP.json") for phase in ROOTS]
    assert east["known"] == west["known"] and east["actor"] != west["actor"]
    known = east["known"]
    assert known["layout_id"] == "vertical_offset_corridor"
    assert abs(east["actor"]["phase_rad"] - west["actor"]["phase_rad"]) > 3.
    cells = worker.occupancy(known, template)
    worker.audit_cells(known, template, cells)
    drive = OUT / "drive"
    drive.mkdir()
    encoded_map = json.dumps(known, separators=(",", ":"), sort_keys=True).encode() + b"\n"
    public = drive / "PUBLIC_STATIC_GEOMETRY.json"
    public.write_bytes(encoded_map)
    grid = drive / "PUBLIC_STATIC_GRID.json"
    raster = {**template, "source": str(public.relative_to(ROOT)), "source_sha256": digest(public),
              "data": (100 * cells.astype(int).ravel()).tolist()}
    grid.write_text(json.dumps(raster, separators=(",", ":")) + "\n")
    routes = read(GEOMETRY / "drive/RESULT.json")["phases"]
    frontends = {}
    for phase, tick in ROOTS.items():
        task = routes[phase]["forward_search"]["task"]
        assert task["layout_id"] == known["layout_id"]
        frontends[phase] = phase_frontends(worker, phase, tick, task, grid, drive)
    (drive / "RESULT.json").write_text(json.dumps({"completed": True, "layout_id": known["layout_id"],
        "legacy_grid_exact": True, "verified_map_cells": int(cells.size), "changed_public_cells": int(np.count_nonzero(cells != old_cells)),
        "frontends": frontends, "new_physical_steps": 0, "new_solver_calls": 0, "new_formal_assignments": 0}, indent=2) + "\n")


if __name__ == "__main__":
    main()
