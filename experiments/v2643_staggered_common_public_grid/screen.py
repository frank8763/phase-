"""Qualify the raster and first causal grid on the registered staggered map."""
import gzip
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from dispatch import EXP, OUT, ROOT, STATIC_ROOT, load


ORIGINAL = EXP / "v1331_common_static_map/PUBLIC_STATIC_GRID.json"
PUBLIC = STATIC_ROOT / "PUBLIC_MAP.json"
SETUP = STATIC_ROOT / "REFERENCE/drive/vehicle/SETUP.json"
RPP = EXP / "v1966_rpp_current_interface/current_map.py"
MPPI = EXP / "v2032_mppi_first_common_parallel/current_map.py"


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def occupancy(known, template):
    step = template["resolution"]
    width, height = template["width"], template["height"]
    left, bottom = template["origin"][:2]
    xx, yy = np.meshgrid(left + (np.arange(width) + .5) * step,
                         bottom + (np.arange(height) + .5) * step)
    occupied = (xx - step / 2 < -5.) | (xx + step / 2 > 5.) | (yy - step / 2 < -5.) | (yy + step / 2 > 5.)
    for x, y, half_x, half_y in known["known_rectangles"]:
        occupied |= (abs(xx - x) <= half_x + step / 2 + 1e-12) & (abs(yy - y) <= half_y + step / 2 + 1e-12)
    for x, y, radius in known["known_circles"]:
        dx, dy = np.maximum(abs(xx - x) - step / 2, 0.), np.maximum(abs(yy - y) - step / 2, 0.)
        occupied |= dx * dx + dy * dy <= radius * radius + 1e-12
    return occupied


def audit_cells(known, template, occupied):
    step = template["resolution"]
    left, bottom = template["origin"][:2]
    expected = np.zeros_like(occupied)
    for row, col in np.ndindex(occupied.shape):
        x = left + (col + .5) * step
        y = bottom + (row + .5) * step
        x0, x1, y0, y1 = x - step / 2, x + step / 2, y - step / 2, y + step / 2
        boundary = x0 < -5. or x1 > 5. or y0 < -5. or y1 > 5.
        rectangle = any(x1 >= cx - hx - 1e-12 and x0 <= cx + hx + 1e-12
                        and y1 >= cy - hy - 1e-12 and y0 <= cy + hy + 1e-12
                        for cx, cy, hx, hy in known["known_rectangles"])
        circle = any((cx - min(max(cx, x0), x1)) ** 2 + (cy - min(max(cy, y0), y1)) ** 2 <= radius ** 2 + 1e-12
                     for cx, cy, radius in known["known_circles"])
        expected[row, col] = boundary or rectangle or circle
    assert np.array_equal(expected, occupied)


def verify_frontends(root, task, grid_file):
    packet_path = STATIC_ROOT / "REFERENCE/drive/vehicle/SENSORS.json.gz"
    with gzip.open(packet_path, "rt") as stream:
        packet, = json.load(stream)
    scan = {name: packet[name] for name in ("native_tick", "time", "xy", "yaw", "ranges")}
    assert scan["native_tick"] == scan["time"] == 0
    with np.load(SETUP.parent / "INITIAL_STATE.npz", allow_pickle=False) as archive:
        native = archive["state"]
        assert native[0] == 0. and np.array_equal(native[1:3], scan["xy"])
    body = [*scan["xy"], scan["yaw"], 0., 0.]
    measurement = hashlib.sha256(json.dumps({"body": body, "scan": scan}, sort_keys=True,
                                            separators=(",", ":")).encode()).hexdigest()
    report = {}
    for method, path in (("RPP", RPP), ("MPPI", MPPI)):
        frontend = load(path, f"staggered_{method}")
        request = {"schema": "PHASE_CURRENT_SOLVER_INPUT_V1", "run_id": "v2640-staggered-grid",
                   "method": method, "native_tick": 0, "sim_time": 0., "body": body, "scan": scan,
                   "steering": [], "controller_memory": {}, "goal_xy": task["goal_xy"],
                   "public_route": [point[:2] for point in task["signed_path"]],
                   "measurement_source_packet_sha256": measurement, "motion_class_prior_only": True,
                   "physical_authority": False}
        built = []
        for map_path in (ORIGINAL, grid_file):
            frontend.PUBLIC = map_path
            instance = frontend.Frontend(np, public_sha256=digest(map_path), parameter_sha256=digest(frontend.PARAMS))
            grid = instance.build(request)
            assert grid["public_map_sha256"] == digest(map_path)
            assert grid["source_receipt_packet_sha256"] == measurement
            built.append(grid)
        legacy, staggered = built
        assert legacy["footprint_xy"] == staggered["footprint_xy"]
        assert legacy["scan_marked_cells"] == staggered["scan_marked_cells"]
        assert legacy["origin"] == staggered["origin"]
        cells = np.asarray(staggered["cells"], np.uint8)
        changed = int(np.count_nonzero(cells != legacy["cells"]))
        assert changed > 0
        report[method] = {"new_costmap_sha256": hashlib.sha256(cells.tobytes()).hexdigest(),
                          "changed_costmap_cells": changed, "same_scan_marked_cells": len(staggered["scan_marked_cells"]),
                          "public_map_sha256": staggered["public_map_sha256"],
                          "parameter_sha256": staggered["parameter_sha256"]}
        (root / (method+"_ROOT_COSTMAP.json")).write_text(json.dumps(staggered, separators=(",", ":")) + "\n")
    return report


def main():
    assert os.sched_getaffinity(0) == {4} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    freeze = read(OUT / "SOURCE_READBACK.json")
    for file, sha in freeze["files"].items():
        assert digest(ROOT / file) == sha, file
    template = read(ORIGINAL)
    original = ROOT / template["source"]
    assert digest(original) == template["source_sha256"]
    old_cells = occupancy(read(original), template)
    assert np.array_equal(old_cells.astype(int).ravel() * 100, template["data"])
    known = read(PUBLIC)
    assert known == read(SETUP)["known"]
    staggered = occupancy(known, template)
    audit_cells(known, template, staggered)
    data = {**template, "source": str(PUBLIC.relative_to(ROOT)), "source_sha256": digest(PUBLIC),
            "data": (staggered.astype(int).ravel() * 100).tolist()}
    drive = OUT / "drive"
    drive.mkdir()
    grid = drive / "PUBLIC_STATIC_GRID.json"
    grid.write_text(json.dumps(data, separators=(",", ":")) + "\n")
    result = {"completed": True, "layout_id": known["layout_id"], "old_grid_rebuilt_exactly": True,
              "independently_audited_cells": int(staggered.size),
              "changed_public_grid_cells": int(np.count_nonzero(staggered != old_cells)),
              "first_frame_frontends": verify_frontends(drive, read(STATIC_ROOT / "TASK.json"), grid),
              "new_physical_steps": 0, "new_solver_calls": 0, "new_formal_assignments": 0}
    (drive / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
