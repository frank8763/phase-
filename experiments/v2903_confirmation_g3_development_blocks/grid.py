"""Prepare all original development grids and verify their frozen digests."""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2854_confirmation_input_adapter")]
from experiments.v2854_confirmation_input_adapter.check import raster
from experiments.v2854_confirmation_input_adapter import inputs

if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {4}
    out = Path(sys.argv[1])
    template = inputs.read(ROOT / inputs.GRID_TEMPLATE)
    root = ROOT / "runs/v2854_confirmation_input_adapter/GEOMETRY.json"
    witnesses = {row["layout_id"]: row for row in inputs.read(root)["results"]["layouts"]}
    layouts = inputs.read(inputs.DESIGN / "REGISTRATION.json")["layouts"]
    for layout in layouts:
        if layout["split"] != "development":
            continue
        key = layout["layout_id"]
        witness = witnesses[key]
        public = inputs.public_inputs(layout, witness["reference_sha256"])
        grid = {name: template[name] for name in ("origin", "width", "height", "resolution")}
        grid.update(data=raster(public, template), public_input_sha256=inputs.digest(inputs.encode(public)))
        raw = inputs.encode(grid)
        assert inputs.digest(raw) == witness["grid_sha256"]
        destination = out / f"{key}.json"
        if destination.exists():
            assert destination.read_bytes() == raw
        else:
            with destination.open("xb") as stream:
                stream.write(raw)
