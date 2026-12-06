"""Independently verify the shared south-layout public raster."""
from datetime import datetime, timezone
import hashlib
import json
import os
import sys

from dispatch import EXP, GRID, OUT, PHASES, ROOT, RUNS, ZERO, load


def main():
    assert os.sched_getaffinity(0) == {4}
    with (OUT / "GRID.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = EXP / "v2643_staggered_common_public_grid"
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "phase_v2746_grid_inputs")
        raster = load(source / "screen.py", "phase_v2746_grid")
    finally:
        sys.modules["dispatch"] = previous
    template = raster.read(raster.ORIGINAL)
    maps = [ZERO / phase / "PUBLIC_MAP.json" for phase in PHASES]
    known = raster.read(maps[0])
    hashes = []
    for phase, path in zip(PHASES, maps, strict=True):
        tag = f"phase-v2738-supplemental-dynamic-zero-{phase.replace('_', '-')}-native-zero"
        receipt = raster.read(RUNS / f"{tag}-20261206-transport/REMOTE_CLOSURE.json")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert receipt["verified_members"] > 0 and receipt["git_readback"]["files"][str(path.relative_to(ROOT))] == digest
        assert known == raster.read(path) == raster.read(ZERO / phase / "REFERENCE/drive/vehicle/SETUP.json")["known"]
        hashes.append(digest)
    assert hashes[0] == hashes[1]
    cells = raster.occupancy(known, template)
    raster.audit_cells(known, template, cells)
    rendered = {**template, "source": str(maps[0].relative_to(ROOT)), "source_sha256": hashes[0],
                "data": (100 * cells.astype(int).ravel()).tolist()}
    output = GRID / "drive/PUBLIC_STATIC_GRID.json"
    output.parent.mkdir(parents=True)
    with output.open("x") as stream:
        json.dump(rendered, stream, separators=(",", ":"))
        stream.write("\n")
    print(f"Verified {cells.size} cells against both admitted phase maps", flush=True)


if __name__ == "__main__":
    main()
