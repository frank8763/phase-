"""Rasterize and independently check the identical public map for all native frontends."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / Path(__file__).resolve().parent.name
ZERO = RUNS / "v2731_new_layout_dynamic_zero"
PHASES = tuple(f"east_opening_negative_offset_{phase}_axis_limit" for phase in ("positive", "negative"))


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {4}
    with (OUT / "GRID.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = EXP / "v2643_staggered_common_public_grid"
    assert "dispatch" not in sys.modules
    sys.modules["dispatch"] = load(source / "dispatch.py", "phase_v2734_raster_inputs")
    try:
        raster = load(source / "screen.py", "phase_v2734_raster")
    finally:
        del sys.modules["dispatch"]
    template = raster.read(raster.ORIGINAL)
    maps = [ZERO / key / "PUBLIC_MAP.json" for key in PHASES]
    known = raster.read(maps[0])
    for key, path in zip(PHASES, maps, strict=True):
        assert known == raster.read(path) == raster.read(ZERO / key / "REFERENCE/drive/vehicle/SETUP.json")["known"]
        tag = f"phase-v2731-new-layout-dynamic-zero-{key.replace('_', '-')}-native-zero"
        proof = raster.read(RUNS / f"{tag}-20261206-transport/REMOTE_CLOSURE.json")
        assert proof["verified_members"] > 0
        assert hashlib.sha256(path.read_bytes()).hexdigest() == proof["git_readback"]["files"][str(path.relative_to(ROOT))]
    cells = raster.occupancy(known, template)
    raster.audit_cells(known, template, cells)
    data = {**template, "source": str(maps[0].relative_to(ROOT)),
            "source_sha256": hashlib.sha256(maps[0].read_bytes()).hexdigest(),
            "data": (100 * cells.astype(int).ravel()).tolist()}
    drive = OUT / "grid/drive"
    drive.mkdir(parents=True)
    with (drive / "PUBLIC_STATIC_GRID.json").open("x") as stream:
        json.dump(data, stream, separators=(",", ":"))
        stream.write("\n")
    print(f"Verified {cells.size} cells against both admitted phase maps", flush=True)


if __name__ == "__main__":
    main()
