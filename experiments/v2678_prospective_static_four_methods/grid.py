"""Rasterize the new admitted public layout using the audited cell rule."""
import hashlib
import json
import os
import sys

import numpy as np

from dispatch import EXP, GRID, KEY, QUALIFICATION, ROOT, load


def main():
    assert os.sched_getaffinity(0) == {4}
    source = EXP / "v2643_staggered_common_public_grid"
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "phase_v2678_raster_inputs")
        raster = load(source / "screen.py", "phase_v2678_frozen_raster")
    finally:
        sys.modules["dispatch"] = previous
    template = raster.read(raster.ORIGINAL)
    known_path = QUALIFICATION / KEY / "PUBLIC_MAP.json"
    known = raster.read(known_path)
    assert known == raster.read(QUALIFICATION / KEY / "REFERENCE/drive/vehicle/SETUP.json")["known"]
    cells = raster.occupancy(known, template)
    raster.audit_cells(known, template, cells)
    data = {**template, "source": str(known_path.relative_to(ROOT)),
            "source_sha256": hashlib.sha256(known_path.read_bytes()).hexdigest(),
            "data": (100 * cells.astype(int).ravel()).tolist()}
    drive = GRID / "drive"
    drive.mkdir(parents=True)
    (drive / "PUBLIC_STATIC_GRID.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print(f"Verified {cells.size} public grid cells", flush=True)


if __name__ == "__main__":
    main()
